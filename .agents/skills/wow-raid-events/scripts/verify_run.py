#!/usr/bin/env python3
"""Reconcile a one-iteration English SimC trace, JSON2 and a reviewed ledger."""
import argparse
from collections import Counter, defaultdict
import json
import math
from pathlib import Path
import re
import sys

from audit_route import mapping, ms, read_trace, static_windows
from build_route import immunity, validate

DAMAGE = re.compile(r"(\d+\.\d{3}) (Player|Pet) '(.*?)' .*? Enemy '(.*?)' for ([\d.]+) \S+ damage")
BUFF = re.compile(r"(\d+\.\d{3}) Player '(.*?)' (gains|loses) Buff '(.*?)'")
STRENGTH = re.compile(r"\bvalue=([0-9.eE+-]+),")
SUMMON = re.compile(r"\d+\.\d{3} Enemy '(.*?)' summons (\S+)")
SWITCH = re.compile(r"(\d+\.\d{3}) Player '(.*?)' schedules execute for Action 'retarget'")
ACTION = re.compile(r"\d+\.\d{3} Player '.*?' Action '(.*?)'")


def load(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def budget(row, cycles, events):
    """Report separate observed and snapshot comparisons, never clamp output."""
    contact = row.get("contact", {})
    by_source = Counter()
    for _, source, value in events:
        by_source[source] += value
    total = sum(by_source.values())
    result = dict(simulated=total, by_source=dict(by_source), cycles=[],
                  observed_damage=None, snapshot_allowance=None, warnings=[])
    if "group_hp" not in contact:
        result["warnings"].append("no damage evidence")
        return result
    def amount(value):
        if type(value) is not int or value < 0:
            raise ValueError("invalid HP or shield evidence")
        return value

    hp = amount(contact["group_hp"]) + amount(contact["external_hp"])
    if "absorbed" in row and amount(row["absorbed"]) != sum(amount(c["group_total"]) for c in cycles):
        raise ValueError("target absorption differs from shield cycles")
    complete = True
    pools = 0
    for cycle in cycles:
        part = dict(status=cycle["status"], shield=cycle["shield_id"], absorbed=amount(cycle["total"]))
        if cycle["status"] == "balanced":
            a, b = cycle["applied_ms"], cycle["removed_ms"]
            if amount(a) > amount(b) or amount(cycle["initial"]) - amount(cycle["remaining"]) != cycle["total"]:
                raise ValueError("invalid balanced shield cycle")
            pools += cycle["initial"]
            sources = Counter()
            for t, source, value in events:
                if a <= t < b:
                    sources[source] += value
            part.update(initial=cycle["initial"], remaining=cycle["remaining"], start_ms=a,
                        end_ms=b, by_source=dict(sources), simulated_during=sum(sources.values()))
            if sum(sources.values()) > cycle["initial"] + hp + .01:
                result["warnings"].append("above cycle shield plus full-window HP damage")
        else:
            complete = False
        result["cycles"].append(part)
    observed = hp + sum(c["total"] for c in cycles)
    result["observed_damage"] = observed
    result["observed_hp_damage"] = hp
    if total > observed + .01:
        result["warnings"].append("above observed damage")
    if not complete or contact.get("heal_allowance") is None:
        result["warnings"].append("incomplete shield or healing evidence")
    else:
        healing = amount(contact["heal_allowance"])
        result["shield_plus_observed_hp"] = pools + hp
        if cycles and total > pools + hp + 0.01:
            result["warnings"].append("above full shields plus observed HP damage")
        result["sources_over_observed"] = sorted(k for k,v in by_source.items() if v > observed + .01)
        samples = contact.get("max_hp_samples", [])
        if len(samples) == 1:
            result["snapshot_allowance"] = amount(samples[0]) + healing + pools
            if total > result["snapshot_allowance"] + 0.01:
                result["warnings"].append("above snapshot allowance")
        else:
            result["warnings"].append("missing or changing maximum HP")
    return result


def same_times(expected, actual):
    return len(expected) == len(actual) and all(abs(a-b) <= 1 for a, b in zip(expected, actual))


def scenario_targets(path, ledger):
    """Join a checked, GUID-commented count=1 fixed scenario to the original evidence."""
    names, _ = mapping(path)
    inverse = {v[:-1]: k for k,v in names.items()}
    original = {t["guid"]: t for t in ledger["targets"] + ledger.get("point_only", [])}
    targets = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not re.match(r"raid_events\+?=/adds,", line.strip()):
            continue
        opts = dict(part.split("=", 1) for part in line.strip().split(",")[1:])
        actor = opts["name"]
        guid = inverse[actor]
        start = float(opts.get("first", opts.get("timestamps")))
        length = float(opts["duration"])
        if not 0 <= start < start+length <= ledger["duration"] + .000001:
            raise ValueError(f"{actor}: invalid single window")
        if any(float(opts[k]) != length for k in ("duration_min", "duration_max")):
            raise ValueError("use a fixed-time control")
        targets.append(dict(original[guid], start=start, end=start+length, simc_name=actor,
                            kind="boss" if opts.get("type") == "add_boss" else "trash"))
    return targets


def verify(ledger, trace, report, expected_buffs=None, roles=None, scenario=None, *,
           preserve_dots=False, primary_action="bear_melee", capture=None):
    duration, targets, lust = validate(ledger)
    end = round(duration*1000)
    static = static_windows(ledger)
    if scenario:
        if static:
            raise ValueError("use the generator ledger directly for static bosses")
        targets = scenario_targets(scenario, ledger)
        if roles is None:
            roles = [t["guid"] for t in ledger["targets"] if t["kind"] == "boss"] or None
    sim = report["sim"]
    if sim["options"]["iterations"] != 1 or not sim["options"].get("log"):
        raise ValueError("supply the one-iteration log=1 JSON2 from this trace")
    players = sim["players"]
    owners = {p["name"]: p for p in players}
    if not owners or len(owners) != len(players):
        raise ValueError("need unique player names")
    issues, warnings = [], []
    if ledger.get("key", {}).get("completeness", {}).get("status") == "review":
        issues.append("fragment: full-key conclusions blocked")
    if ledger.get("key", {}).get("completeness", {}).get("status") == "unchecked":
        warnings.append("key roster requires review")
    if ledger.get("bloodlust_status") == "review":
        warnings.append("unmodeled or ambiguous haste pairs")
    if any(not p["approved"] for t in targets for p in t.get("phase_evidence", [])):
        warnings.append("unapproved immunity candidates in ledger")
    names = {t["guid"]: t["simc_name"] + ("" if immunity(t) else "1") for t in targets}
    dynamic = {t["simc_name"] for t in targets if not immunity(t)}
    adds = [e["name"] for e in sim.get("raid_events", []) if e["type"] == "adds"]
    if Counter(adds) != Counter(dynamic):
        issues.append("JSON2 add list differs")
    if not set(static) <= {x["name"] for x in sim.get("targets", [])}:
        issues.append("JSON2 static bosses missing")
    priority = {t["guid"] for t in targets if t["kind"] == "boss"}
    if roles is not None and priority != set(roles):
        issues.append("priority selection differs from ledger")
    if not priority:
        warnings.append("no declared priority targets")
    damage = defaultdict(list)
    gains, losses = defaultdict(list), defaultdict(list)
    strengths = defaultdict(list)
    actual = {name: name for name in static}
    switches, primary, ticks = [], defaultdict(list), defaultdict(list)

    def collect():
        for line in trace:
            if m := SUMMON.match(line):
                actual[m[1]+"_"+m[2]] = m[2]
            elif preserve_dots and (m := SWITCH.match(line)):
                switches.append(ms(m[1]))
            elif m := BUFF.match(line):
                store = gains if m[3] == "gains" else losses
                store[m[2], m[4]].append(ms(m[1]))
                if m[3] == "gains" and m[4] == "bloodlust":
                    value = STRENGTH.search(line)
                    strengths[m[2]].append(float(value[1]) if value else None)
            elif m := DAMAGE.match(line):
                value = float(m[5])
                if preserve_dots and (action := ACTION.match(line)):
                    if action[1] == primary_action:
                        primary[m[4]].append(ms(m[1]))
                    if " ticks (" in line and not value:
                        ticks[m[4]].append(ms(m[1]))
                if value > 0:
                    owner = m[3] if m[2] == "Player" else "Pet:"+m[3]
                    damage[m[4]].append((ms(m[1]), owner, value))
            yield line
    guards = {}
    windows = read_trace(collect(), end, static=static, preserve_dots=preserve_dots,
                         guard_report=guards)
    for actor, guard in guards.items():
        if not all(guard.values()):
            warnings.append(f"{actor}: missing terminal protection, check later iterations")
    if preserve_dots and len(players) != 1:
        raise ValueError("DoT mode needs a single player")
    if set(windows) != set(names.values()):
        raise ValueError("trace actor set differs from ledger")
    for enemy in damage.keys() - actual.keys():
        issues.append(f"positive damage to anchor or unmapped actor: {enemy}")
    by_actor = {actual[k]: v for k,v in damage.items() if k in actual}
    cycles = defaultdict(list)
    for cycle in (ledger.get("key", {}).get("absorbs") or {}).get("cycles", []):
        cycles[cycle["target"]].append(cycle)
    totals, bosses = Counter(), Counter()
    budgets, phases = {}, []
    for row in targets:
        guid = row["guid"]
        actor = names[guid]
        events = by_actor.get(actor, [])
        if capture is not None:
            capture[guid] = events
        a, b = windows[actor]
        if not same_times([round(row["start"]*1000), round(row["end"]*1000)], [a,b]):
            issues.append(f"{actor}: different summon or dismissal time")
        if any(t < a-1 or t > b+1 for t, _, v in events):
            issues.append(f"{actor}: damage outside lifetime")
        for t, source, value in events:
            totals[source] += value
            if guid in priority:
                bosses[source] += value
        for start, finish in immunity(row):
            before = sum(v for t, _, v in events if t < start)
            during = sum(v for t, _, v in events if start <= t < finish)
            after = sum(v for t, _, v in events if t >= finish)
            other = sum(v for name, items in by_actor.items() if name != actor
                        for t, _, v in items if start <= t < finish)
            phases.append(dict(guid=guid, start_ms=start, end_ms=finish, before=before,
                               during=during, after=after, other_during=other))
            if preserve_dots:
                changes = [t for t in switches if start <= t < finish]
                wasted = [t for t in primary[actor] if start <= t < finish]
                on_others = sum(start <= t < finish for k,v in primary.items() if k != actor for t in v)
                phases[-1].update(primary_action=primary_action, primary_on_protected=wasted,
                                  primary_elsewhere=on_others, retarget_ms=changes,
                                  zero_ticks=sum(start <= t < finish for t in ticks[actor]))
                if not changes or not on_others:
                    issues.append(f"{actor}: retarget or alternate primary attack missing")
                elif any(t > changes[0] for t in wasted):
                    issues.append(f"{actor}: primary attack on protected boss after retarget")
                elif wasted:
                    warnings.append(f"{actor}: primary attack during retarget latency")
            if during:
                issues.append(f"{actor}: damage during immunity")
            if not before or not after or not other:
                warnings.append(f"{actor}: missing phase control damage")
        budgets[guid] = budget(row, cycles[guid], events)
    if totals.keys() - owners.keys():
        issues.append("pet or unmapped damage needs owner reconciliation")
    results = {}
    schedules = expected_buffs or {}
    if set(schedules) - owners.keys():
        raise ValueError("unknown expected buff recipient")
    for name,p in owners.items():
        cd = p["collected_data"]
        if (any(cd[k]["count"] != 1 for k in ("fight_length", "dps", "prioritydps") if k in cd)
                or not math.isclose(cd["fight_length"]["mean"], duration, abs_tol=.001)):
            issues.append(f"{name}: duration or sample count differs")
        if "dps" not in cd:
            raise ValueError(f"{name}: no measured DPS in JSON2")
        dps = cd["dps"]["mean"]
        prio = cd.get("prioritydps", {}).get("mean")
        if not math.isclose(totals[name]/duration, dps, abs_tol=.01):
            issues.append(f"{name}: total DPS attribution differs")
        if priority and (prio is None or not math.isclose(bosses[name]/duration, prio, abs_tol=.01)):
            issues.append(f"{name}: missing or different priority DPS")
        if not priority and prio:
            issues.append(f"{name}: unexpected priority damage")
        buffs = {"bloodlust": [round(t*1000) for t in lust], **schedules.get(name, {})}
        if buffs["bloodlust"] != [round(t*1000) for t in lust]:
            raise ValueError("conflicting Bloodlust schedules")
        checked = {}
        for buff, times in buffs.items():
            if (not isinstance(times,list) or any(type(t) is not int or not 0 <= t < end for t in times)
                    or times != sorted(times)):
                raise ValueError("expected sorted buff gain timestamps in milliseconds")
            observed = gains[name,buff]
            starts = [b["start_count"] for b in p.get("buffs", []) if b["name"] == buff]
            checked[buff] = dict(expected=times, actual=observed, losses=losses[name,buff],
                                 json_starts=starts)
            if times and not starts:
                warnings.append(f"{name}: {buff} missing from JSON2, checking trace only")
            if not same_times(times, observed) or (starts and sum(starts) != len(times)):
                issues.append(f"{name}: {buff} gains differ")
            if buff == "bloodlust":
                checked[buff]["values"] = strengths[name]
                if any(v != .3 for v in strengths[name]):
                    issues.append(f"{name}: missing or unexpected Bloodlust strength")
                ends = [t+40000 for t in times if t+40000 < end]
                if not same_times(ends, [t for t in losses[name,buff] if t < end]):
                    issues.append(f"{name}: Bloodlust losses differ")
        results[name] = dict(dps=dps, prioritydps=prio, trace_priority= bosses[name]/duration,
                             buffs=checked)
    return dict(schema_version=1, issues=issues, warnings=warnings, players=results,
                iteration_guards=guards,
                phases=phases, by_guid=budgets, budget_flags=dict(Counter(
                    flag for x in budgets.values() for flag in x["warnings"])))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("trace", type=Path)
    parser.add_argument("json2", type=Path)
    parser.add_argument("--buffs", type=Path, help="Player to buff to gain times in ms")
    parser.add_argument("--priority-guid", action="append")
    parser.add_argument("--preserve-dots", action="store_true")
    parser.add_argument("--primary-action", default="bear_melee", help="Single-target trace action")
    parser.add_argument("--scenario", type=Path, help="GUID-commented fixed .simc instead of ledger timings")
    args = parser.parse_args()
    try:
        with args.trace.open(encoding="utf-8-sig") as stream:
            result = verify(load(args.ledger), stream, load(args.json2),
                            load(args.buffs) if args.buffs else None, args.priority_guid, args.scenario,
                            preserve_dots=args.preserve_dots, primary_action=args.primary_action)
        print(json.dumps(result, indent=2, allow_nan=False))
        return int(bool(result["issues"]))
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
