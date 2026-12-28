#!/usr/bin/env python3
"""Compare direct Guardian Thrash hit sets with fixed windows on first and later iterations."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from audit_route import ms, read_trace, static_windows
from build_route import generate, immunity, validate
from verify_run import load, scenario_targets

PROBE = "actions.precombat=bear_form\nactions=thrash,if=time>0\n"
STRIKE = re.compile(r"(\d+\.\d{3}) Player 'Probe' Action 'thrash' \(\d+\) hits Enemy '(.*?)' for ([\d.]+) ")
SPAWN = re.compile(r"\d+\.\d{3} Enemy '(.*?)' summons (\S+)")


def analyze(lines, duration, targets, static, preserve_dots=False):
    """Check all direct hits, including zeroes. Never group different actions together."""
    casts = defaultdict(list)
    aliases = {}
    guards = {}

    def collect():
        for line in lines:
            if m := STRIKE.match(line):
                casts[ms(m[1])].append((m[2], float(m[3])))
            elif m := SPAWN.match(line):
                aliases[m[1]+"_"+m[2]] = m[2]
            yield line

    windows = read_trace(collect(), duration, static=static, preserve_dots=preserve_dots,
                         guard_report=guards)
    expected = {}
    edges = {0, duration}
    for t in targets:
        phases = immunity(t)
        actor = t["simc_name"] + ("" if phases else "1")
        a,b = round(t["start"]*1000), round(t["end"]*1000)
        expected[actor] = a,b,phases
        edges.update((a,b))
        for pair in phases:
            edges.update(pair)
    if set(windows) != set(expected) or any(
            abs(a-expected[k][0]) > 1 or abs(b-expected[k][1]) > 1 for k,(a,b) in windows.items()):
        raise ValueError("fixed windows differ from ledger or scenario")
    skipped, failures, counts = [], [], Counter()
    for stamp,hits in casts.items():
        if any(stamp+d in edges for d in (-1,0,1)):
            skipped.append(stamp)
            continue
        required, immune = set(), set()
        for k,(a,b,phases) in expected.items():
            if a <= stamp < b:
                if any(u <= stamp < v for u,v in phases):
                    immune.add(k)
                else:
                    required.add(k)
        if preserve_dots:
            required.update(immune)
        actual = Counter(aliases.get(k,k) for k,_ in hits)
        wrong = [k for k,v in hits if k in immune and v > 0]
        counts[len(hits)] += 1
        if actual != Counter(required) or wrong:
            failures.append(dict(ms=stamp, expected=len(required), actual=len(hits),
                                 extra=sorted((actual-Counter(required)).elements()),
                                 missing=sorted(required-actual.keys()), immune_damage=wrong))
    if not counts:
        raise ValueError("no interior direct Thrash samples, check probe and windows")
    return dict(checked=sum(counts.values()), count_histogram=dict(counts),
                boundary_ms=skipped, mismatches=failures, iteration_guards=guards)


def probe(exe, ledger, iterations=3, seed=55123, scenario=None, preserve_dots=False):
    if iterations < 2 or seed < 1:
        raise ValueError("need a later iteration and a positive seed")
    duration, targets, _ = validate(ledger)
    static = static_windows(ledger)
    if scenario:
        if static or preserve_dots:
            raise ValueError("use the generator ledger for static bosses")
        targets = scenario_targets(scenario, ledger)
        overlay = PROBE + scenario.read_text(encoding="utf-8-sig")
    else:
        overlay = generate(ledger, exact=True, observed=True, preserve_dots=preserve_dots,
                           apl=PROBE if preserve_dots else None)
        if not preserve_dots:
            overlay = PROBE + overlay
    result = dict(schema_version=1, runs=[], seed=seed, preserve_dots=preserve_dots,
                  binary_sha256=hashlib.sha256(exe.read_bytes()).hexdigest(),
                  overlay_sha256=hashlib.sha256(overlay.encode()).hexdigest())
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp)
        (path/"probe.simc").write_bytes(overlay.encode())
        for n in (1, iterations):
            trace = path/f"iteration{n}.txt"
            cmd = [str(exe.resolve()), "druid=Probe", "spec=guardian", "level=90", "probe.simc",
                   f"iterations={n}", "threads=1", f"seed={seed}", "debug_each=1",
                   "output="+trace.name, f"json2=run{n}.json"]
            p = subprocess.run(cmd, cwd=path, capture_output=True, timeout=300)
            if p.returncode or f"Iteration #{n} ------".encode() not in p.stdout:
                raise ValueError("debug_each iteration not confirmed: " +
                                 (p.stderr+p.stdout)[:300].decode(errors="replace"))
            doc = load(path/f"run{n}.json")
            sim = doc["sim"]
            if (sim["options"]["iterations"] != n or len(sim["players"]) != 1
                    or sim["players"][0]["name"] != "Probe"):
                raise ValueError("need a standalone fixed encounter overlay for one probe")
            with trace.open(encoding="utf-8-sig") as stream:
                run = analyze(stream, round(duration*1000), targets, static, preserve_dots)
            result["runs"].append(dict(run, iteration=n, command=cmd, revision=doc.get("git_revision")))
            trace.unlink()
    result["passed"] = all(not r["mismatches"] for r in result["runs"])
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--simc", type=Path, required=True)
    parser.add_argument("--scenario", type=Path, help="GUID-commented fixed overlay without player or APL")
    parser.add_argument("--preserve-dots", action="store_true")
    parser.add_argument("--iterations", type=int, default=3)
    parser.add_argument("--seed", type=int, default=55123)
    args = parser.parse_args()
    try:
        result = probe(args.simc, load(args.ledger), args.iterations, args.seed,
                       args.scenario, args.preserve_dots)
        print(json.dumps(result, indent=2, allow_nan=False))
        return int(not result["passed"])
    except (OSError, ValueError, TypeError, KeyError, IndexError, subprocess.TimeoutExpired) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    sys.exit(main())
