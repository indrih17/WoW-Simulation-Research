#!/usr/bin/env python3
"""Compare independent fixed-route JSON2 series, with repeats grouped by engine and data."""
import argparse
from collections import defaultdict
import hashlib
import json
import math
from pathlib import Path
import sys


def digest(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, allow_nan=False).encode()).hexdigest()


def sample(data):
    n = data["count"]
    if type(n) is not int or n < 2:
        raise ValueError("need at least two measured iterations")
    for field in ("mean", "mean_std_dev"):
        v = data[field]
        if type(v) not in (int, float) or not math.isfinite(v) or v < 0:
            raise ValueError(f"invalid {field}")
    return {k: data[k] for k in ("count", "mean", "mean_std_dev")}


def extract(doc, player, actions=()):
    sim = doc["sim"]
    opt = sim["options"]
    if len(sim["players"]) != 1 or sim["players"][0]["name"] != player:
        raise ValueError("need exactly one matching actor")
    p = sim["players"][0]
    cd = p["collected_data"]
    dbc = opt["dbc"]
    db = dbc[dbc["version_used"]]
    if p["dbc"] != dbc or not doc.get("git_revision") or not db.get("wow_version"):
        raise ValueError("missing or inconsistent build metadata")
    engine = [doc["git_revision"], dbc["version_used"], db["wow_version"], db["hotfix_hash"]]
    if type(opt["seed"]) is not int or opt["seed"] <= 0 or opt.get("log"):
        raise ValueError("need a positive seed and statistical series")
    duration = cd["fight_length"]
    if not opt["fixed_time"] or duration["min"] != duration["max"] or duration["min"] <= 0:
        raise ValueError("need a fixed common duration")
    controls = {k:v for k,v in opt.items() if k not in ("seed", "iterations", "threads", "target_error")}
    actor = {k:p[k] for k in ("name", "specialization", "level", "race", "role", "talents", "gear")}
    for k in ("potion", "food", "temporary_enchant", "flask", "augmentation", "action_list"):
        actor[k] = p.get(k)
    metrics = {"dps": sample(cd["dps"])}
    if "prioritydps" in cd:
        metrics["prioritydps"] = sample(cd["prioritydps"])
    if any(x["count"] != duration["count"] for x in metrics.values()):
        raise ValueError("inconsistent sample counts")
    events = [{k:v for k,v in e.items() if k != "saved_duration"} for e in sim["raid_events"]]
    if not any(e["type"] == "adds" for e in events):
        raise ValueError("no add events in JSON2")
    if actions and not cd.get("action_sequence"):
        raise ValueError("requested actions need an exported action sequence")
    sequence = {name: [[e["time"], e.get("target")] for e in cd.get("action_sequence", [])
                       if e.get("name") == name and not e.get("queue_failed")] for name in actions}
    return dict(engine=engine, seed=opt["seed"], settings=digest([actor, controls, duration["min"]]),
                duration=duration["min"], events=digest(events), samples=metrics,
                exported_sequence=sequence, add_names=[e["name"] for e in events if e["type"] == "adds"])


def pool(samples):
    n = sum(x["count"] for x in samples)
    return dict(count=n, mean=sum(x["mean"]*x["count"] for x in samples)/n,
                mean_std_dev=math.hypot(*(x["mean_std_dev"]*x["count"] for x in samples))/n)


def difference(left, right):
    delta = right["mean"] - left["mean"]
    radius = 1.96 * math.hypot(left["mean_std_dev"], right["mean_std_dev"])
    return dict(baseline=left, candidate=right, delta=delta,
                percent=100*delta/left["mean"] if left["mean"] else None,
                ci95=[delta-radius, delta+radius],
                direction="up" if delta > radius else "down" if delta < -radius else "uncertain")


def compare(pairs):
    groups = defaultdict(list)
    used = set()
    for a,b in pairs:
        if a["engine"] != b["engine"] or a["settings"] != b["settings"]:
            raise ValueError("different builds, actors, duration or settings in a pair")
        key = tuple(a["engine"])
        for x in (a,b):
            if (key, x["seed"]) in used:
                raise ValueError("repeated seed within build: independence not established")
            used.add((key, x["seed"]))
        groups[key].append((a,b))
    results = []
    for key, group in groups.items():
        for side in (0,1):
            if len({(p[side]["events"],p[side]["settings"]) for p in group}) != 1:
                raise ValueError("changed scenario or profile across repeats")
        metrics = {}
        for metric in ("dps", "prioritydps"):
            if not all(metric in x["samples"] for pair in group for x in pair):
                metrics[metric] = {"status": "unavailable"}
                continue
            left, right = [[p[i]["samples"][metric] for p in group] for i in (0,1)]
            repeats = [difference(a,b) for a,b in zip(left,right)]
            combined = difference(pool(left),pool(right))
            directions = {r["direction"] for r in repeats}
            if len(group) < 2:
                status = "single_series"
            elif len(directions) == 1 and combined["direction"] in directions - {"uncertain"}:
                status = "replicated"
            else:
                status = "not_replicated"
            metrics[metric] = dict(status=status, pooled=combined, runs=repeats)
        results.append(dict(engine=key, metrics=metrics, pairs=group))
    if not results:
        raise ValueError("at least one pair is required")
    return {"schema_version": 1, "builds": results,
            "assumption": "Independent means. Verify binary, expanded inputs and random streams separately."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--player", required=True)
    parser.add_argument("--action", action="append", default=[],
                        help="Include times and targets from the exported sequence (repeatable)")
    parser.add_argument("--pair", nargs=2, type=Path, action="append", required=True,
                        metavar=("BASELINE", "CANDIDATE"))
    args = parser.parse_args()
    def load(path):
        raw = path.read_bytes()
        result = extract(json.loads(raw.decode("utf-8-sig")), args.player, args.action)
        return dict(result, file=str(path), sha256=hashlib.sha256(raw).hexdigest())
    try:
        result = compare([(load(a),load(b)) for a,b in args.pair])
        print(json.dumps(result, indent=2, allow_nan=False))
    except (OSError, ValueError, TypeError, KeyError, IndexError, AttributeError, OverflowError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
