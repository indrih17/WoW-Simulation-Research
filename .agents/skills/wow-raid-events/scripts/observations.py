"""Additional evidence for the same qualifying CLEU events as the route audit."""
from collections import defaultdict

from absorbs import parse_absorb, positive
from log_checks import Facts, damage


LUST = {2825, 32182, 80353, 264667, 390386}
DRUMS = {1243972}


class Evidence:
    def __init__(self, player=None, extra_lust=(), procs=()):
        self.player = player
        self.facts = Facts()
        self.procs = {str(s) for s in procs}
        self.lust = LUST.union(extra_lust, DRUMS)
        self.pairs = []
        self.auras = []
        self.deaths = defaultdict(list)
        self.names = defaultdict(set)
        self.local = set()
        self.players = set()
        self.attacks = defaultdict(lambda: defaultdict(set))
        self.kinds = defaultdict(set)
        self.damage = {}
        self.absorbed = {}

    def actor(self, guid, flags):
        if guid.startswith("Player-") and int(flags, 16) & 7:
            self.players.add(guid)
            if int(flags, 16) & 1:
                self.local.add(guid)

    def aura(self, row, t):
        if row[5].startswith("Player-") and row[12] == "BUFF" and int(row[9]) in self.lust:
            self.actor(row[5], row[7])
            self.auras.append({"ms": t, "event": row[0], "source": row[1],
                               "recipient": row[5], "spell_id": int(row[9])})

    def attack(self, row, t):
        guid = row[5]
        self.names[guid].add(row[6])
        absorbed = row[0] == "SPELL_ABSORBED"
        bounds = self.absorbed if absorbed else self.damage
        a, b = bounds.get(guid, (t, t))
        bounds[guid] = min(a, t), max(b, t)
        self.actor(row[1], row[3])
        if not row[1].startswith("Player-") or (not absorbed and damage(row) == 0):
            return
        if absorbed:
            attack = parse_absorb(row)[1]
        elif row[0].startswith("SWING_"):
            attack = "swing"
        else:
            attack = str(positive(row[9]))
        if self.player == row[1] or (self.player == "self" and row[1] in self.local):
            value = parse_absorb(row)[2] if absorbed else damage(row)
            self.facts.contacts[guid].append((t, row[1], attack, row[0], value or 0))
            self.attacks[row[1]][t, attack].add(guid)
            self.kinds[guid, t, attack].add(row[0])

    def finish(self, roster, duration):
        self.players.update(roster)
        if self.player == "self":
            if len(self.local) != 1:
                raise ValueError("need one unambiguous local player, or pass an exact player GUID")
            self.player, = self.local
        if self.player is not None and self.player not in self.players:
            raise ValueError("player GUID absent from roster and affiliated player evidence")
        stamps = [r["ms"] for r in self.auras]
        stamps.extend(t for times in self.deaths.values() for t in times)
        if any(t > duration for t in stamps):
            raise ValueError("event outside selected key")

    def player_records(self):
        records = defaultdict(list)
        for (t, attack), targets in sorted(self.attacks.get(self.player, {}).items()):
            for guid in targets:
                records[guid].append((t, attack, targets))
        return records

    def bloodlust(self, duration):
        """Preserve raw transitions. Only model unambiguous, non-overlapping applications."""
        events = [r for r in self.auras if r["recipient"] == self.player]
        self.pairs = []
        active = {}
        for event in events:
            key = event["source"], event["spell_id"]
            t = event["ms"]
            if event["event"] == "SPELL_AURA_APPLIED":
                pair = dict(spell_id=key[1], source=key[0], start_ms=t, end_ms=None,
                            status="overlap" if active else "open")
                for other in active.values():
                    other["status"] = "overlap"
                active[key] = pair
                self.pairs.append(pair)
            elif event["event"] == "SPELL_AURA_REMOVED" and key in active:
                pair = active.pop(key)
                pair["end_ms"] = t
                if pair["status"] == "open":
                    if key[1] in DRUMS:
                        pair["status"] = "drums_unmodeled"
                    elif abs(t - pair["start_ms"] - 40000) > 100:
                        pair["status"] = "duration_review"
                    else:
                        pair["status"] = "fixed_40s_proxy"
            elif key in active:
                active[key]["status"] = "refresh_review"
            else:
                self.pairs.append(dict(spell_id=key[1], source=key[0], start_ms=None,
                                       end_ms=t, status="orphan"))
        starts = []
        for pair in self.pairs:
            if pair["status"] == "fixed_40s_proxy":
                t = pair["start_ms"]
                if t >= duration or (starts and t < starts[-1] + 40000):
                    pair["status"] = "overlap"
                else:
                    starts.append(t)
        status = "review" if len(starts) != len(self.pairs) else (
            "fixed_40s_proxy" if starts else "no_selected_gains")
        return [t / 1000 for t in starts], status


def overlap_ms(hits, guid, selected):
    """Intersect one window with the union of other selected windows."""
    cursor, end = hits[guid]
    total = 0
    for a, b in sorted(hits[g] for g in selected if g != guid):
        if a >= end:
            break
        total += max(0, min(b, end) - max(a, cursor))
        cursor = max(cursor, b)
    return total


def missing_impact(hits, missing, evidence, meta, priority):
    """Describe omitted windows and actual player evidence, without predicting DPS."""
    if not priority <= hits.keys():
        raise ValueError("priority GUID missing from selected log windows")
    records = evidence.player_records()
    shields = meta["absorbs"]
    results = []
    for guid in sorted(missing, key=lambda g: (hits[g][0] - hits[g][1], g)):
        start, end = hits[guid]
        row = {"guid": guid, "names": sorted(evidence.names[guid]),
               "contact": evidence.facts.summary(guid, evidence.player, evidence.procs),
               "window_ms": [start, end], "duration_ms": end - start,
               "other_target_overlap_ms": overlap_ms(hits, guid, hits),
               "retained_target_overlap_ms": overlap_ms(hits, guid, hits.keys() - missing.keys()),
               "priority": guid in priority if priority else None,
               "other_priority_overlap_ms": overlap_ms(hits, guid, priority) if priority else None,
               "group_absorbed": shields["by_target"].get(guid, 0) if shields else None,
               "absorb_only": guid in shields["absorb_only"] if shields else None,
               "player": None}
        if evidence.player:
            events = records[guid]
            multi = [(t, attack, targets - {guid}) for t, attack, targets in events
                     if attack != "swing" and len(targets) > 1]
            row["player"] = {
                "observed": bool(events),
                "spell_or_swing": sorted({attack for _, attack, _ in events}),
                "distinct_ms": len({t for t, _, _ in events}),
                "also_on_retained": any(others - missing.keys() for _, _, others in multi),
                "also_on_priority": any(others & priority for _, _, others in multi) if priority else None,
                "same_ms_multi_target": [
                    [t, attack, sorted(evidence.kinds[guid, t, attack]), sorted(others)]
                    for t, attack, others in multi]}
        results.append(row)
    return {"player_guid": evidence.player, "priority_guids": sorted(priority),
            "missing_target_seconds": sum(r["duration_ms"] for r in results) / 1000,
            "player_observed_targets": sum(r["player"]["observed"] for r in results)
            if evidence.player else None,
            "targets": results}
