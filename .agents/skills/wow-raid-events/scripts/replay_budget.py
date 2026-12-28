#!/usr/bin/env python3
"""Replay measured group damage with one simulated actor and refit fixed add durations."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import statistics
import subprocess
import sys
import tempfile

from build_route import fmt, generate, immunity, validate
from verify_run import load, scenario_targets, verify


def positive(value):
    if type(value) is not int or value <= 0:
        raise ValueError("expected a positive integer")
    return value


def evidence(row, cycles, player):
    """Only unambiguous single pools with a final death, no healing or unknown ownership."""
    c = row["contact"]
    start, end = round(row["start"]*1000), round(row["end"]*1000)
    if immunity(row) or row["group_ms"] != [start, end] or start >= end:
        raise ValueError("use an unchanged positive group window on a dynamic add")
    if len(row["death_ms"]) != 1 or positive(row["death_ms"][0]) < end:
        raise ValueError("need a single observed death at or after last contact")
    if (c["heal_allowance"] != 0 or c["external_hp"] != 0 or c["affiliated_nonplayers"]
            or not isinstance(player, str) or not player.startswith("Player-")):
        raise ValueError("need one selected player and no healing, external damage or pet ambiguity")
    hp = positive(c["group_hp"])
    if "hp_events" not in c:
        raise ValueError("reconstruct with --budget-npc for this NPC")
    pools = [(c["hp_events"], hp, c["player_hp"], start, end)]
    if cycles:
        if len(cycles) != 1:
            raise ValueError("multiple shield cycles need a separate model")
        cycle, = cycles
        if (cycle["status"] != "balanced" or cycle["remaining"] != 0 or
                cycle["target"] != row["guid"] or cycle["initial"] != cycle["total"] or
                cycle["total"] != cycle["group_total"] or row["absorbed"] != cycle["total"]):
            raise ValueError("need a depleted, balanced group shield")
        lo, hi = cycle["applied_ms"], cycle["removed_ms"]
        if type(lo) is not int or type(hi) is not int or not 0 <= lo <= start <= hi <= row["death_ms"][0]:
            raise ValueError("shield must be present at first contact")
        pools.append(([(t,g,n) for t,g,_,n in cycle["records"]], positive(cycle["total"]),
                      c["player_absorbed"], start, min(end,hi)))
    elif row["absorbed"] or c["player_absorbed"] or c["max_hp_samples"] != [hp]:
        raise ValueError("HP-only replay requires observed damage equal to stable maximum HP")
    other = []
    for records,total,mine,lo,hi in pools:
        if not records or type(mine) is not int:
            raise ValueError("missing per-source totals")
        amount = own = 0
        for t,source,value in records:
            if type(t) is not int or not lo <= t <= hi or not source.startswith("Player-"):
                raise ValueError("ambiguous source or out-of-window damage")
            amount += positive(value)
            if source == player:
                own += value
            else:
                other.append((t,value))
        if (amount,own) != (total,mine):
            raise ValueError("group or selected-player sum differs from evidence")
    return dict(start=start, original=end, budget=hp+row["absorbed"], others=other,
                actor=row["simc_name"])


def crossing(pool, events):
    """Earlier of observed end and first exhaustion plus 1 ms. Never extend absent history."""
    timeline = [(t,0,n) for t,n in pool["others"]]
    for t,_,v in events:
        if not math.isfinite(v) or v <= 0 or not pool["start"]-1 <= t <= pool["original"]+1:
            raise ValueError("invalid simulated hit")
        timeline.append((t,1,v))
    left = pool["budget"]
    for t,_,v in sorted(timeline):
        left -= v
        if left <= 0:
            end = min(pool["original"], t+1)
            if end <= pool["start"]:
                raise ValueError("nonpositive replay window")
            return dict(end=end, exhausted_ms=t, excess_at_crossing=-left, unspent=0)
    return dict(end=pool["original"], exhausted_ms=None, excess_at_crossing=0, unspent=left)


def resize(source, pools, ends):
    """Edit only the selected fixed duration triplets. Preserve all other scenario lines."""
    changed = set()
    actors = {v["actor"]:g for g,v in pools.items()}
    def replace(m):
        line = m[0]
        parts = line.strip().split(",")[1:]
        opts = dict(x.split("=", 1) for x in parts)
        g = actors.get(opts["name"])
        if g is None:
            return line
        if (g in changed or len(parts) != len(opts) or opts.get("count") != "1" or
                float(opts.get("duration_stddev", 0)) != 0 or
                len({"first","timestamps"} & opts.keys()) != 1):
            raise ValueError("need one deterministic add per GUID")
        changed.add(g)
        pool = pools[g]
        a = float(opts.get("first",opts.get("timestamps")))*1000
        span = pool["original"]-pool["start"]
        if (not math.isclose(a,pool["start"],abs_tol=.000001) or
                any(not math.isclose(float(opts[k])*1000,span,abs_tol=.000001)
                    for k in ("duration","duration_min","duration_max"))):
            raise ValueError("window differs from original")
        if not pool["start"] < ends[g] <= pool["original"]:
            raise ValueError("cannot extend the measured window")
        if ends[g] == pool["original"]:
            return line
        length = fmt((ends[g]-pool["start"])/1000)
        return re.sub(r"(,duration(?:_min|_max)?=)[^,\s]+",lambda x:x[1]+length,line)
    result = re.sub(r"^[ \t]*raid_events\+?=/adds,.*$",replace,source,flags=re.M)
    if changed != pools.keys():
        raise ValueError("missing selected scenario actor")
    return result


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def replay(args):
    ledger = load(args.ledger)
    _, targets, _ = validate(ledger)
    if (ledger.get("access") != "group" or ledger["key"]["completeness"]["status"] != "screened"
            or ledger["key"]["include_late"]):
        raise ValueError("use a screened group ledger without late extensions")
    if len(set(args.seed)) != len(args.seed) or min(args.seed) < 1:
        raise ValueError("use distinct positive seeds")
    if not 2 <= args.max_passes <= 20 or len(set(args.guid)) != len(args.guid):
        raise ValueError("need distinct spawn GUIDs and 2 to 20 passes")
    if args.scenario:
        if any(immunity(t) for t in targets):
            raise ValueError("use the generator ledger directly for static bosses")
        targets = scenario_targets(args.scenario, ledger)
        source = args.scenario.read_text(encoding="utf-8-sig")
    else:
        source = generate(ledger, exact=True, observed=True)
    by_guid = {r["guid"]:r for r in targets}
    pools = {}
    cycles = ledger["key"]["absorbs"]["cycles"]
    for g in args.guid:
        pools[g] = evidence(by_guid[g], [c for c in cycles if c["target"]==g], ledger["player_guid"])
    original = {g:p["original"] for g,p in pools.items()}
    resize(source, pools, original)
    identities = [args.simc, args.actor, args.ledger] + ([args.scenario] if args.scenario else [])
    result = dict(schema_version=1, inputs={str(p.resolve()):digest(p) for p in identities},
                  player=args.player, original_ms=original, seeds=[], converged=True)
    args.output.mkdir(parents=True, exist_ok=False)
    exe, actor = str(args.simc.resolve()), str(args.actor.resolve())
    for seed in args.seed:
        history, seen, first = [], set(), {}
        ends = original.copy()
        status = "pass_limit"
        for step in range(args.max_passes):
            seen.add(tuple(ends.items()))
            overlay = resize(source, pools, ends)
            capture = {}
            with tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                path = folder/"variant.simc"
                path.write_bytes(overlay.encode())
                cmd = [exe, actor, path.name, "threads=1", "iterations=1", "log=1",
                       f"seed={seed}", "json2=run.json"]
                with (folder/"trace.txt").open("wb") as stream:
                    proc = subprocess.run(cmd, cwd=folder, stdout=stream, stderr=subprocess.PIPE, timeout=300)
                if proc.returncode:
                    raise ValueError(f"SimC failed on seed {seed}: "+proc.stderr[:400].decode(errors="replace"))
                report = load(folder/"run.json")
                expected = ledger
                if not args.scenario:
                    expected = dict(ledger, targets=[dict(t,end=ends[t["guid"]]/1000)
                                    if t["guid"] in ends else t for t in ledger["targets"]])
                with (folder/"trace.txt").open(encoding="utf-8-sig") as stream:
                    check = verify(expected, stream, report, scenario=path if args.scenario else None,
                                   capture=capture)
                if check["issues"] or list(check["players"]) != [args.player]:
                    raise ValueError(f"seed {seed}: player or verification mismatch {check['issues']}")
                scores = check["players"][args.player]
                options = report["sim"]["options"]
                if options["seed"] != seed:
                    raise ValueError("seed differs from request")
                measured = {g:crossing(pool,capture[g]) for g,pool in pools.items()}
                if not step:
                    first = {g:capture[g] for g in pools}
                def prefix(g, data):
                    return [e for e in data[g] if e[0] < ends[g]]
                history.append(dict(ends_ms=ends, measured=measured, command=cmd, sha256=digest(path),
                    warnings=check["warnings"], revision=report.get("git_revision"), dbc=options["dbc"],
                    dps=scores["dps"], prioritydps=scores["prioritydps"],
                    prefix_changed=[g for g in pools if prefix(g,first)!=prefix(g,capture)]))
            proposal = {g:v["end"] for g,v in measured.items()}
            if proposal == ends:
                status = "stable"
                break
            if tuple(proposal.items()) in seen:
                status = "cycle"
                break
            ends = proposal
        if status == "stable":
            (args.output/f"seed-{seed}.simc").write_bytes(overlay.encode())
        else:
            result["converged"] = False
        result["seeds"].append(dict(seed=seed,status=status,passes=history))
    if result["converged"]:
        result["mean_end_ms"] = {g:round(statistics.mean(
            r["passes"][-1]["ends_ms"][g] for r in result["seeds"])) for g in pools}
        (args.output/"mean.simc").write_bytes(resize(source,pools,result["mean_end_ms"]).encode())
        for k in ("dps","prioritydps"):
            series = [r["passes"] for r in result["seeds"]]
            if all(p[k] is not None for s in series for p in s):
                deltas = [s[-1][k]-s[0][k] for s in series]
                result[k] = dict(mean_delta=statistics.mean(deltas), count=len(deltas),
                                 paired_se=statistics.stdev(deltas)/math.sqrt(len(deltas))
                                 if len(deltas)>1 else None)
    (args.output/"report.json").write_text(json.dumps(result,indent=2,allow_nan=False),encoding="utf-8")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    for k in ("actor", "simc", "output"):
        parser.add_argument("--"+k, required=True, type=Path)
    parser.add_argument("--scenario", type=Path, help="GUID-commented fixed overlay")
    parser.add_argument("--player", required=True, help="JSON2 actor corresponding to the logged player")
    parser.add_argument("--guid", required=True, action="append", help="Selected spawn, repeatable")
    parser.add_argument("--seed", required=True, type=int, action="append")
    parser.add_argument("--max-passes", type=int, default=5)
    args = parser.parse_args()
    try:
        result = replay(args)
        print(args.output/"report.json")
        return int(not result["converged"])
    except (OSError, ValueError, KeyError, TypeError, IndexError, AttributeError,
            OverflowError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
