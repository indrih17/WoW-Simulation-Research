"""Advanced v22 parsing, boundary checks and contact evidence."""
from collections import Counter, defaultdict, deque
import csv

from absorbs import parse_absorb

MISSES = {"SPELL_MISSED", "SPELL_PERIODIC_MISSED", "RANGE_MISSED", "SWING_MISSED"}
HEALS = {"SPELL_HEAL", "SPELL_PERIODIC_HEAL"}
ENCOUNTERS = {"ENCOUNTER_START", "ENCOUNTER_END"}
DAMAGE = {"SWING_DAMAGE", "SWING_DAMAGE_LANDED", "SPELL_DAMAGE",
          "SPELL_PERIODIC_DAMAGE", "RANGE_DAMAGE"}


def parse_row(payload, line):
    """WoW may backslash-escape quotes. Preserve other slashes and CSV doubled quotes."""
    try:
        # COMBATANT_INFO is nested, only the first two fields are needed.
        if payload.startswith("COMBATANT_INFO,"):
            return payload.split(",", 2)[:2]
        text = payload.rstrip("\r\n").replace('\\"', '""')
        row = next(csv.reader([text], strict=True))
        kind = row[0]
        if kind.startswith("CHALLENGE_MODE_"):
            if len(row) < 5:
                raise ValueError("short key marker")
            for i in ((2, 4) if kind == "CHALLENGE_MODE_START" else (1, 2, 3, 4)):
                int(row[i])
        elif kind in ENCOUNTERS:
            int(row[1])
            if kind == "ENCOUNTER_END" and row[5] not in ("0", "1"):
                raise ValueError("invalid encounter outcome")
        else:
            if len(row) < 9 or not row[1] or not row[5]:
                raise ValueError("missing actor fields")
            for index in (3, 4, 7, 8):
                int(row[index], 16)
            if kind == "SPELL_ABSORBED":
                parse_absorb(row)
            if kind.startswith("SPELL_AURA_") or (
                    kind in MISSES | DAMAGE | HEALS and not kind.startswith("SWING_")):
                int(row[9])
                int(row[11], 16)
                if len(row) < 13:
                    raise ValueError("missing aura or miss type")
            if kind == "SWING_MISSED" and len(row) < 10:
                raise ValueError("missing swing miss type")
            if kind in DAMAGE | HEALS:
                base = 9 if kind.startswith("SWING_") else 12
                if len(row) < base + (29 if kind in DAMAGE else 24):
                    raise ValueError("truncated advanced record")
                for index in (2, 3, 19, 20, 21):
                    int(row[base + index])
                if kind in DAMAGE:
                    damage(row)
        return row
    except (csv.Error, IndexError, ValueError, StopIteration) as exc:
        raise ValueError(f"line {line}: invalid CLEU fields: {exc}") from exc


class SwingPairs:
    """Match one late target snapshot to one unconsumed source record."""
    def __init__(self):
        self.recent = deque()
        self.mirrors = []

    def observe(self, row, t, line, dead):
        if row[0] not in ("SWING_DAMAGE", "SWING_DAMAGE_LANDED") or len(row) < 31:
            return False
        while self.recent and self.recent[0][0] < t - 50:
            self.recent.popleft()
        key = (row[1], row[5], *map(int, row[28:31]))
        if row[0] == "SWING_DAMAGE":
            if row[9] == row[1]:
                self.recent.append((t, line, key))
            return False
        matches = [p for p in self.recent if p[2] == key and 0 <= t - p[0] <= 50]
        if len(matches) != 1 or row[9] != row[5]:
            # Never reuse ambiguous candidates to explain a later record.
            for match in matches:
                self.recent.remove(match)
            return False
        previous, = matches
        self.recent.remove(previous)
        if dead and row[11] == "0":
            self.mirrors.append({"guid": row[5], "lines": [previous[1], line],
                                 "hp": 0, "max_hp": int(row[12]),
                                 "source_ms": previous[0], "landed_ms": t})
            return True
        return False


def completeness(timer, duration, encounters, roster, expected=()):
    flags = []
    completed = {e["id"] for e in encounters if e["event"] == "ENCOUNTER_END" and e["success"]}
    missing = sorted(set(expected) - completed)
    if missing:
        flags.append("missing_expected_encounters")
    if timer <= 0 or abs(timer - duration) > max(120000, min(300000, duration * .15)):
        flags.append("timer_discrepancy")
    active = None
    for event in encounters:
        if event["event"] == "ENCOUNTER_START":
            if active is not None:
                flags.append("unclosed_encounter")
            active = event["id"]
        else:
            if active != event["id"]:
                flags.append("encounter_end_without_start")
            active = None
    if active is not None:
        flags.append("unclosed_encounter")
    if encounters and encounters[0]["ms"] < 5000:
        flags.append("early_encounter")
    if roster != 5:
        flags.append("check_roster")
    blocking = set(flags) - {"check_roster"}
    return {"status": "review" if blocking else "unchecked" if flags else "screened",
            "flags": flags, "timer_ms": timer, "timer_minus_wall_ms": timer - duration,
            "missing_encounters": missing, "encounters": encounters}


def damage(row):
    """Effective HP damage only. A mirrored landed swing is a snapshot."""
    if row[0] in ("SWING_DAMAGE_LANDED", "SPELL_ABSORBED"):
        return 0
    idx = 28 if row[0] == "SWING_DAMAGE" else 31
    if len(row) <= idx + 2:
        raise ValueError("truncated damage")
    amount, overkill = int(row[idx]), int(row[idx+2])
    if amount < 0 or overkill > amount:
        raise ValueError("invalid damage or overkill")
    return amount - max(0, overkill)


class Facts:
    def __init__(self):
        self.immune = defaultdict(list)
        self.buffs = defaultdict(list)
        self.positive = defaultdict(list)
        self.health = defaultdict(set)
        self.healed = Counter()
        self.group_hp = Counter()
        self.budget_npcs = set()
        self.hp_events = defaultdict(list)
        self.external_hp = Counter()
        self.contacts = defaultdict(list)
        self.mirrored = defaultdict(set)
        self.pets = defaultdict(set)

    def event(self, row, t):
        guid, kind = row[5], row[0]
        if kind in MISSES:
            if not int(row[3], 16) & 7:
                return
            reason = row[9 if kind == "SWING_MISSED" else 12]
            attack = "swing" if kind == "SWING_MISSED" else row[9]
            if reason == "IMMUNE":
                self.immune[guid].append((t, attack))
            if reason == "ABSORB":
                self.mirrored[guid, row[1], t, attack].add(kind)
        elif kind in HEALS:
            # Conservative upper estimate including overheal, not effective HP.
            self.healed[guid] += max(0, int(row[31]), int(row[32]))
        elif row[12] == "BUFF":
            self.buffs[guid, row[1], int(row[9])].append((kind, t))

    def record(self, row, t, eligible):
        guid = row[5]
        if row[0] != "SPELL_ABSORBED":
            idx = 9 if row[0].startswith("SWING") else 12
            if row[idx] == guid and int(row[idx+3]) > 0:
                self.health[guid].add(int(row[idx+3]))
            amount = damage(row)
            if amount:
                totals = self.group_hp if eligible else self.external_hp
                totals[guid] += amount
                if self.budget_npcs and guid.split("-")[-2] in self.budget_npcs and eligible:
                    self.hp_events[guid].append([t, row[1], amount])
        else:
            amount = 0
        if eligible and (row[0] == "SPELL_ABSORBED" or amount):
            self.positive[guid].append(t)
            if not row[1].startswith("Player-"):
                self.pets[guid].add(row[1])

    def phases(self, approved):
        """Keep aura evidence separate from explicit user approval."""
        result = defaultdict(list)
        for (guid, caster, spell), rows in sorted(self.buffs.items()):
            if guid not in self.immune and spell not in approved:
                continue
            start = None
            for kind, t in rows:
                if kind == "SPELL_AURA_APPLIED":
                    start = t if start is None else -1
                elif kind == "SPELL_AURA_REMOVED":
                    if start is not None and 0 <= start < t:
                        misses = [(u, s) for u, s in self.immune[guid] if start <= u < t]
                        if misses or spell in approved:
                            conflicts = sum(start <= u < t for u in self.positive[guid])
                            result[guid].append(dict(aura=spell, caster=caster, start_ms=start,
                                end_ms=t, immune_records=len(misses), positive_records=conflicts,
                                approved=spell in approved and bool(misses) and not conflicts))
                    start = None
                else:
                    start = -1
        return result

    def summary(self, guid, player, procs):
        buckets = defaultdict(set)
        absorbed = hp = 0
        for t, source, attack, kind, value in self.contacts[guid]:
            if source != player:
                continue
            if kind == "SPELL_ABSORBED":
                absorbed += value
                mirrors = self.mirrored.get((guid, source, t, attack), set())
                buckets["absorbed"].add(attack)
                origin = next(iter(mirrors)) if len(mirrors) == 1 else "unknown"
            else:
                hp += value
                origin = kind
            category = ("periodic" if "PERIODIC" in origin else
                        "unresolved" if origin == "unknown" else "direct")
            buckets[category].add(attack)
            if attack in procs:
                buckets["declared_proc"].add(attack)
        stamps = self.positive.get(guid, [])
        return dict(player_hp=hp if player else None, player_absorbed=absorbed if player else None,
                    player_attacks={k: sorted(v) for k, v in buckets.items()},
                    affiliated_nonplayers=sorted(self.pets.get(guid, [])),
                    group_hp=self.group_hp[guid], external_hp=self.external_hp[guid],
                    max_hp_samples=sorted(self.health.get(guid, [])),
                    heal_allowance=self.healed[guid],
                    largest_gap_ms=max((b-a for a,b in zip(stamps,stamps[1:])), default=0))
