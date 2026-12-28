#!/usr/bin/env python3
"""Compare one advanced WoW key with one English SimC fixed-time log=1 trace."""
import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import datetime, timedelta
from pathlib import Path

from build_route import immunity, validate
from absorbs import AURAS, Shields
from observations import Evidence, missing_impact
from log_checks import DAMAGE, ENCOUNTERS, HEALS, MISSES, SwingPairs, completeness, parse_row

RELEVANT = DAMAGE | AURAS | ENCOUNTERS | HEALS | MISSES | {"CHALLENGE_MODE_START", "CHALLENGE_MODE_END", "UNIT_DIED",
                             "COMBATANT_INFO", "SPELL_ABSORBED"}
CLOCK = re.compile(r"(\d+/\d+/\d{4} \d\d:\d\d:\d\d\.\d{3})(\d?)")
EVENT = re.compile(r"(\d+\.\d{3}) Enemy '(.*?)' (summons|dismisses) (\S+)")
HIT = re.compile(r" hits Enemy '(.*?)' for (\d+(?:\.\d+)?) \S+ damage")
STAMP = re.compile(r"(\d+\.\d{3}) ")


def ms(value):
    return int(value.replace(".", ""))


def read_key(lines, key=None, include_late=False, damage_only=False, evidence=None, expected=()):
    """Use millisecond wall time. Never combine attempts or mirrored files."""
    starts = 0
    selected = finished = False
    version = None
    hits, deaths, roster, late = {}, set(), set(), {}
    shields, damage_guids = Shields(), set()
    swings, encounters = SwingPairs(), []
    for n, line in enumerate(lines, 1):
        stamp, _, payload = line.partition("  ")
        kind = payload.split(",", 1)[0]
        if kind == "COMBAT_LOG_VERSION":
            if finished:
                continue
            fields = payload.strip().split(",")
            if len(fields) < 6 or fields[1:5] != ["22", "ADVANCED_LOG_ENABLED", "1", "BUILD_VERSION"]:
                raise ValueError(f"line {n}: expected advanced combat log v22")
            if selected and version != fields[5]:
                raise ValueError("build changed inside key")
            version = fields[5]
            continue
        if kind == "CHALLENGE_MODE_START":
            if selected:
                raise ValueError("missing key end before next start")
            starts += 1
            if key is None and starts > 1:
                raise ValueError("multiple starts: select a 1-based --key")
            selected = key is None or starts == key
        if not selected or kind not in RELEVANT:
            continue
        if damage_only and (kind in AURAS or kind == "SPELL_ABSORBED"):
            continue
        match = CLOCK.fullmatch(stamp)
        if not match or not version:
            raise ValueError(f"line {n}: unsupported clock or missing version")
        clock = datetime.strptime(match[1], "%m/%d/%Y %H:%M:%S.%f")
        row = parse_row(payload, n)
        if kind == "CHALLENGE_MODE_START":
            zero, suffix, zone, level = clock, match[2], int(row[2]), int(row[4])
            continue
        t = (clock - zero) // timedelta(milliseconds=1)
        if match[2] != suffix or t < 0:
            raise ValueError(f"line {n}: inconsistent clock")
        if kind == "CHALLENGE_MODE_END":
            if int(row[1]) != zone or row[2] != "1" or int(row[3]) != level or t <= 0:
                raise ValueError("selected key failed or end marker differs")
            duration = t
            timer = int(row[4])
            selected, finished = False, True
            if key is not None:
                break
        elif kind in ENCOUNTERS:
            encounters.append(dict(ms=t, id=int(row[1]), event=kind,
                                   success=kind == "ENCOUNTER_END" and row[5] == "1"))
        elif kind == "COMBATANT_INFO":
            if row[1].startswith("Player-"):
                roster.add(row[1])
        elif kind == "UNIT_DIED":
            deaths.add(row[5])
            if evidence and row[5].startswith(("Creature-", "Vehicle-")):
                evidence.deaths[row[5]].append(t)
        elif kind in AURAS and row[5].startswith("Player-"):
            if evidence:
                evidence.aura(row, t)
        elif row[5].startswith(("Creature-", "Vehicle-")):
            guid = row[5]
            if evidence and kind in AURAS | MISSES | HEALS:
                evidence.facts.event(row, t)
            if kind in MISSES | HEALS:
                continue
            if kind in AURAS:
                shields.aura(row, t)
                continue
            group = bool(int(row[3], 16) & 0x7)
            hostile = bool(int(row[7], 16) & 0x40)
            eligible = group and (hostile or (include_late and guid in hits))
            if swings.observe(row, t, n, guid in deaths):
                if evidence:
                    evidence.facts.record(row, t, False)
                continue
            if eligible and guid in deaths:
                raise ValueError(f"line {n}: damage after death requires manual review")
            if evidence:
                evidence.facts.record(row, t, eligible)
            if kind == "SPELL_ABSORBED":
                shields.absorb(row, t, eligible)
            elif eligible:
                damage_guids.add(guid)
            if eligible and evidence:
                evidence.attack(row, t)
            if not group:
                continue
            if not hostile:
                if guid in hits:
                    late[guid] = max(t, late.get(guid, t))
                continue
            first, last = hits.get(guid, (t, t))
            hits[guid] = min(first, t), max(last, t)
    if include_late:
        for guid, t in late.items():
            hits[guid] = hits[guid][0], max(hits[guid][1], t)
    if not finished or not hits or max(b for a, b in hits.values()) > duration:
        raise ValueError("need a complete successful key with in-bounds damage")
    if evidence:
        evidence.finish(roster, duration)
    return hits, duration, {"start": zero.isoformat(timespec="milliseconds"), "suffix": suffix,
                            "completeness": completeness(timer, duration, encounters, len(roster), expected),
                            "late_swing_mirrors": swings.mirrors,
                            "absorbs": None if damage_only else shields.report(damage_guids),
                            "build": version, "zone": zone, "level": level,
                            "players": len(roster), "with_death": len(deaths & hits.keys()),
                            "include_late": include_late, "last_nonhostile_ms": late}


STATIC = re.compile(r"(\d+\.\d{3}) Enemy '(.*?)' (gains|loses) Buff 'invulnerable'")
ZERO = re.compile(r"(\d+\.\d{3}) Enemy '(.*?)' (gains|loses) Buff 'vulnerable'")


def static_windows(document):
    """Expected blocked intervals, including time outside the observed lifetime."""
    duration, targets, _ = validate(document)
    result = {}
    for row in targets:
        phases = immunity(row)
        if phases:
            start, end = round(row["start"]*1000), round(row["end"]*1000)
            result[row["simc_name"]] = (start, end, phases)
    return result


def read_trace(lines, duration, anchor_hits=None, static=None, *, preserve_dots=False,
               guard_report=None):
    windows, active = {}, {}
    anchors = set()
    positive = defaultdict(list)
    toggles = defaultdict(list)
    zeros = defaultdict(list)
    protected = set()
    longest = reports = 0
    for line in lines:
        if toggle := STATIC.match(line):
            toggles[toggle[2]].append((ms(toggle[1]), toggle[3]))
        elif toggle := ZERO.match(line):
            stamp = ms(toggle[1])
            if toggle[3] == "gains" and "(value=-1," not in line:
                if preserve_dots and toggle[2] in (static or {}):
                    raise ValueError("unexpected vulnerability multiplier")
            elif toggle[3] == "gains" and duration-3 <= stamp <= duration-2:
                protected.add(toggle[2])
            elif stamp < duration:
                zeros[toggle[2]].append((stamp, toggle[3]))
        if line.startswith("DPS Ranking:"):
            reports += 1
        stamp = STAMP.match(line)
        if stamp:
            longest = max(longest, ms(stamp[1]))
            if anchor_hits is not None and (hit := HIT.search(line)):
                if float(hit[2]) > 0:
                    positive[hit[1]].append([ms(stamp[1]), float(hit[2])])
        match = EVENT.match(line)
        if not match:
            continue
        t, verb, actor = ms(match[1]), match[3], match[4]
        anchors.add(match[2])
        if verb == "summons":
            if actor in active or actor in windows:
                raise ValueError("repeated actor name or multiple iterations")
            active[actor] = t
        elif actor in active:
            start = active.pop(actor)
            if t <= start:
                raise ValueError("nonpositive simulated window")
            windows[actor] = start, t
        elif actor not in windows or t not in (windows[actor][1], duration):
            raise ValueError("unmatched or ambiguous dismissal")
    if preserve_dots and not static:
        raise ValueError("DoT verification needs static boss phases")
    if guard_report is not None:
        terminal = {k for k,(_,b,_) in (static or {}).items() if b < duration}
        for actor in sorted(anchors | terminal | ({"RouteAnchor"} if static else set())):
            released = (duration-1, "loses") in toggles[actor]
            guard_report[actor] = dict(released=released, zero_multiplier=actor in protected)
    for actor, (a, b, phases) in (static or {}).items():
        expected = []
        if preserve_dots:
            soft = [(t, op) for u,v in phases for t,op in [(u,"gains"), (v,"loses")]]
            if len(soft) != len(zeros[actor]) or any(
                    abs(t-u)>1 or op != other for (t,op),(u,other) in zip(soft,zeros[actor])):
                raise ValueError(f"{actor}: zero-damage transitions differ from ledger")
        for start, end in [(0, a), *([] if preserve_dots else phases), (b, duration)]:
            if end > start:
                expected.append((start, "gains"))
                if end < duration:
                    expected.append((end, "loses"))
        actual = toggles[actor]
        if actual and actual[-1] in ((duration, "loses"), (duration-1, "loses")) and b < duration:
            actual.pop()
        if actor in windows or len(expected) != len(actual) or any(
                abs(t-u) > 1 or op != other for (t, op), (u, other) in zip(expected, actual)):
            raise ValueError(f"{actor}: invulnerability transitions differ from ledger")
        windows[actor] = (actual[1][0] if a else 0, actual[-1][0] if b < duration else duration)
    if longest != duration or reports != 1 or active or not windows:
        raise ValueError(f"need one complete English CLI trace with adds, end {duration} ms (saw {longest})")
    if anchor_hits is not None:
        for actor in sorted(anchors):
            anchor_hits.extend([actor, t, amount] for t, amount in positive[actor])
    return windows


def mapping(path):
    if path.suffix.lower() == ".json":
        _, targets, _ = validate(json.loads(path.read_text(encoding="utf-8-sig")))
        return ({t["guid"]: t["simc_name"] + ("" if immunity(t) else "1") for t in targets},
                {t["guid"]: t["pull"] for t in targets})
    names = {}
    pending = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("# GUID "):
            if pending:
                raise ValueError("orphan GUID comment")
            pending = line[7:].split(";")[0].strip()
        elif re.match(r"raid_events\+?=/adds,", line):
            parts = line.split(",")[1:]
            fields = dict(x.split("=", 1) for x in parts)
            if len(fields) != len(parts):
                raise ValueError("duplicate event option")
            if not pending or pending in names or fields.get("count") != "1" or not fields.get("name"):
                raise ValueError("need one unique GUID and named count=1 per event")
            names[pending] = fields["name"] + "1"
            pending = None
        elif pending:
            raise ValueError("expected adds event after GUID")
    if pending or not names or len(set(names.values())) != len(names):
        raise ValueError("empty or ambiguous mapping")
    return names, None


def compare(observed, simulated, duration):
    if duration <= 0:
        raise ValueError("duration must be positive")
    changes = defaultdict(list)
    cuts = {0, duration}
    for side, windows in enumerate((observed, simulated)):
        for guid, (start, end) in windows.items():
            if not 0 <= start <= end <= duration:
                raise ValueError("window outside key")
            if start == end:
                continue
            changes[start].append((side, guid, True))
            changes[end].append((side, guid, False))
            cuts.update((start, end))
    active = [set(), set()]
    mismatches = []
    unequal_sets = hidden = symmetric = 0
    totals = [0, 0]
    empty = [0, 0]
    errors = different = 0
    segments = []
    cuts = sorted(cuts)
    for start, end in zip(cuts, cuts[1:]):
        dt = end - start
        for side, guid, entering in changes[start]:
            if entering:
                active[side].add(guid)
            else:
                active[side].remove(guid)
        counts = list(map(len, active))
        if active[0] != active[1]:
            missing = active[0] - active[1]
            extra = active[1] - active[0]
            mismatches.append([start, end, sorted(missing), sorted(extra)])
            unequal_sets += dt
            hidden += dt if counts[0] == counts[1] else 0
            symmetric += dt * (len(missing) + len(extra))
        for side in range(2):
            totals[side] += dt * counts[side]
            if not counts[side]:
                empty[side] += dt
        if counts[0] != counts[1]:
            different += dt
            errors += dt * abs(counts[0] - counts[1])
        segments.append([start, end, *counts])
    return {"target_seconds": [x / 1000 for x in totals],
            "equal_set_pct": 100 * (duration - unequal_sets) / duration,
            "different_set_seconds": unequal_sets / 1000,
            "equal_count_wrong_set_seconds": hidden / 1000,
            "symmetric_difference_target_seconds": symmetric / 1000,
            "set_mismatches_ms": mismatches,
            "delta_target_seconds": (totals[1] - totals[0]) / 1000,
            "equal_count_pct": 100 * (duration - different) / duration,
            "zero_target_seconds": [x / 1000 for x in empty],
            "different_seconds": different / 1000, "absolute_target_seconds": errors / 1000,
            "segments_ms": segments}


def summarize_groups(groups, hits, sim):
    for group in groups:
        members = group.pop("members")
        subset = [sim[g] for g in members if g in sim]
        group["target_seconds"] = [sum(b - a for a, b in windows) / 1000
                                   for windows in ([hits[g] for g in members], subset)]
        group.update(observed=len(members), matched=len(subset), duration_delta_ms=None)
        if subset:
            a = min(x for x, y in subset)
            b = max(y for x, y in subset)
            group.update(sim_start_ms=a, sim_end_ms=b,
                         duration_delta_ms=(b - a) - (group["end_ms"] - group["start_ms"]))
    return groups


def pull_groups(hits):
    """Connected positive observed windows, independent of simulated timing."""
    groups = []
    for guid in sorted(hits, key=lambda g: (hits[g], g)):
        start, end = hits[guid]
        if start == end:
            continue
        if not groups or start > groups[-1]["end_ms"]:
            groups.append({"start_ms": start, "end_ms": end, "members": []})
        group = groups[-1]
        group["end_ms"] = max(group["end_ms"], end)
        group["members"].append(guid)
    return groups


def reconcile(hits, trace, duration, names, pulls=None):
    if set(names.values()) != set(trace):
        raise ValueError("actor map differs from trace: check names, count and scenario")
    sim = {g: trace[a] for g, a in names.items()}
    common = hits.keys() & sim.keys()
    if not common:
        raise ValueError("no common GUIDs: check key selection")
    result = {"observed": len(hits), "simulated": len(sim), "matched": len(common),
              "point_only": sorted(g for g, (a, b) in hits.items() if a == b),
              "log_only": {g: hits[g] for g in sorted(hits.keys() - common)},
              "sim_only": {g: sim[g] for g in sorted(sim.keys() - common)},
              "all": compare(hits, sim, duration),
              "common": compare({g: hits[g] for g in common}, {g: sim[g] for g in common}, duration)}
    result["by_guid_ms"] = {
        g: [*hits[g], *sim[g], sim[g][0] - hits[g][0], sim[g][1] - hits[g][1]]
        for g in sorted(common, key=lambda g: (hits[g], g))}
    result["pull_proxies"] = summarize_groups(pull_groups(hits), hits, sim)
    if pulls:
        labeled = defaultdict(list)
        for guid in common:
            labeled[pulls[guid]].append(guid)
        result["ledger_pulls"] = summarize_groups([
            {"pull": pull, "members": members,
             "start_ms": min(hits[g][0] for g in members),
             "end_ms": max(hits[g][1] for g in members)}
            for pull, members in sorted(labeled.items())], hits, sim)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("combat_log", type=Path)
    parser.add_argument("trace", type=Path)
    parser.add_argument("mapping", type=Path, help="generator ledger or GUID-commented .simc")
    parser.add_argument("--key", type=int, help="1-based start index, including failed attempts")
    parser.add_argument("--player", help="Exact player GUID or self for local player evidence")
    parser.add_argument("--proc-id", type=int, action="append", default=[], help="Verified proc ID")
    parser.add_argument("--expected-encounter", type=int, action="append", default=[])
    parser.add_argument("--preserve-dots", action="store_true")
    parser.add_argument("--priority-guid", action="append", default=[],
                        help="Observed priority spawn GUID (repeatable)")
    parser.add_argument("--damage-only", action="store_true",
                        help="legacy control excluding SPELL_ABSORBED from observed windows")
    parser.add_argument("--include-late", action="store_true",
                        help="also extend known targets to subsequent non-hostile damage records")
    args = parser.parse_args()
    if any(i <= 0 for i in args.expected_encounter + args.proc_id):
        parser.error("IDs must be positive integers")
    try:
        evidence = Evidence(args.player, procs=args.proc_id)
        with args.combat_log.open(encoding="utf-8-sig") as stream:
            hits, duration, meta = read_key(stream, args.key, args.include_late, args.damage_only,
                                            evidence, args.expected_encounter)
        anchor_hits = []
        static = {}
        if args.mapping.suffix.lower() == ".json":
            ledger = json.loads(args.mapping.read_text(encoding="utf-8-sig"))
            if round(validate(ledger)[0]*1000) != duration:
                raise ValueError("ledger duration differs from selected key")
            static = static_windows(ledger)
            previous = ledger.get("key", {})
            if any(previous.get(k, meta[k]) != meta[k] for k in ("start", "zone", "level", "build")):
                raise ValueError("ledger key differs from selected log")
            if previous.get("completeness", {}).get("status") == "review":
                meta["completeness"]["status"] = "review"
                meta["completeness"]["flags"].append("ledger_requires_review")
        guards = {}
        with args.trace.open(encoding="utf-8-sig") as stream:
            trace = read_trace(stream, duration, anchor_hits, static, preserve_dots=args.preserve_dots,
                               guard_report=guards)
        names, pulls = mapping(args.mapping)
        report = reconcile(hits, trace, duration, names, pulls)
        report["positive_anchor_hits"] = anchor_hits
        report["iteration_guards"] = guards
        report["static_boss_phases_ms"] = static
        report["scope"] = ("fragment" if meta["completeness"]["status"] == "review"
                           else "observed presence, including immune periods")
        report["missing_impact"] = missing_impact(
            hits, report["log_only"], evidence, meta, set(args.priority_guid))
        print(json.dumps({"schema_version": 1, "key": meta, "duration_ms": duration,
                          "order": ["log", "sim"], **report}, indent=2))
    except (OSError, ValueError, IndexError, csv.Error, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
