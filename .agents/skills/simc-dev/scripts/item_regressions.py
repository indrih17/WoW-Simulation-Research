"""Replay four SimC invariants from PR 12089 with a trusted local CLI (Python 3.9+)."""
import argparse
import hashlib
import itertools
import json
from pathlib import Path
import re
import subprocess
import tempfile


class Inconclusive(Exception):
    """The scenario did not exercise the intended path."""


def require(condition, reason):
    if not condition:
        raise Inconclusive(reason)


def tank_checks():
    def tank(run, spec, role, first, second=None, damage=650000):
        extra = (f"trinket2=,id={second},ilevel=280",) if second else ()
        return run(5, "druid=Test", "level=90", f"spec={spec}", f"role={role}",
                   "gear_stamina=10000", f"trinket1=,id={first},ilevel=280",
                   *extra, "actions=use_items/moonfire",
                   f"raid_events=damage,first=1,cooldown=100,amount={damage},type=holy",
                   "fight_style=CastingPatchwerk", "enemy=TrainingTarget", "enemy_health=1000000000")

    def enabled(log):
        return tuple(f"gains Buff '{buff}'" in log for buff in ("realmguard_shielding", "titanforged"))

    def eligibility(run):
        seen = {(spec, role): enabled(tank(run, spec, role, 282510, 282509))
                for spec in ("guardian", "feral") for role in ("tank", "attack")}
        require(seen["guardian", "tank"] == (True, True), "missing positive tank control")
        return all(pair == (spec == "guardian",) * 2 for (spec, _), pair in seen.items()), str(seen)

    def order(run):
        for item, name, amount in [(282510, "realmguard_shielding", 150000),
                                   (282509, "titanforged", 300000)]:
            log = tank(run, "guardian", "tank", item, damage=300000)
            require(re.search(rf"^1\.000 .*instant absorb '{name}' absorbs {amount}(?:\.0+)?\b", log, re.M),
                    f"standalone absorb changed for {item}")
        summaries = []
        for first, second in [(282510, 282509), (282509, 282510)]:
            log = tank(run, "guardian", "tank", first, second)
            require(enabled(log) == (True, True), "item or aura absent")
            require("after mitigation is 650000" in log and "/306600.00)" in log,
                    "damage or health changed, recalculate the threshold")
            events = re.findall(r"^1\.000 .*instant absorb '(realmguard_shielding|titanforged)' absorbs ([\d.]+)",
                                log, re.M)
            require(events, "no absorb trace")
            amounts = sorted((name, round(float(value), 5)) for name, value in events)
            summaries.append((amounts, bool(re.search(r"^1\.000 .*loses Buff 'titanforged'", log, re.M))))
        return summaries[0] == summaries[1], f"(absorbs, shield broken) by slot order {summaries}"

    return eligibility, order


def communicator(run):
    log = run(155, "mage=Test", "level=90", "spec=fire", "role=spell",
              "trinket1=,id=282516,ilevel=280", "actions=use_items/fireball,if=time>5/wait,sec=0.25")
    def times(event):
        return [float(v) for v in re.findall(r"^([\d.]+) Player 'Test' " + event, log, re.M)]
    starts = times("gains Buff 'cosmic_communicator_experiment'")
    ends = times("loses Buff 'cosmic_communicator_experiment'")
    rewards = times("gains Buff 'cosmic_communicator_mastery'")
    require(len(starts) == len(ends) == 2 and all(0 < b-a < 20 for a, b in zip(starts, ends)),
            "need two completed windows before timeout")
    require(0 < ends[1] - ends[0] < 120, "second completion needs to be earlier relative to use")
    require(log.count("decrements Buff 'cosmic_communicator_experiment'") == 8,
            "check cast counting or trace format")
    valid = len(rewards) == 2 and all(a <= r <= b + 0.1 for a, b, r in zip(starts, ends, rewards))
    return valid, f"completed {ends}, awarded {rewards}"


def warding(run):
    # This fixture relies on the deterministic prefix and single-thread warm-up in build 71569.
    def row(n):
        report = run(8, "priest=Test", "level=90", "spec=shadow", "role=spell",
                  "trinket1=,id=288066,ilevel=280", "actions=shadow_word_pain,if=time=0",
                  "actions+=/flash_heal,target=Test", "deterministic=1", iterations=n, seed=20261211)
        player = report["sim"]["players"][0]
        lengths = player["collected_data"]["fight_length"]
        require(lengths["count"] == n - 1 and lengths["min"] == lengths["max"] == 8,
                "sample count or fight length changed")
        return next((b for b in player.get("buffs", [])
                     if b["name"] == "warding_soul_splinter_shield"), {})

    before, first, after = map(row, (19, 20, 21))
    require(before.get("uptime", 0) == 0, "earlier procs changed the fixture")
    require(first.get("duration") == after.get("duration") == 5, "expected a late full five-second shield")
    expected = [100 * 5 / (8 * n) for n in (19, 20)]
    actual = [first["uptime"], after["uptime"]]
    starts = [first["start_count"], after["start_count"]]
    require(all(abs(a-b) < 0.0001 for a, b in zip(starts, (1/19, 1/20))) or starts == [1, 0.5],
            f"prefix changed, inspect events and sample counts {starts}")
    passed = all(abs(a-b) < 0.01 for a, b in zip(actual, expected))
    return passed, f"uptime % {actual}, expected 3.29 and 3.125"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cli", type=Path, help="trusted local SimC executable")
    parser.add_argument("--case", choices=["eligibility", "order", "communicator", "warding"])
    args = parser.parse_args()
    cli = args.cli.resolve()
    if not cli.is_file():
        parser.error("CLI not found")
    print(cli, "SHA256", hashlib.sha256(cli.read_bytes()).hexdigest())
    with tempfile.TemporaryDirectory(prefix="simc-check-") as work:
        runs = itertools.count(1)

        def execute(*options):
            result = subprocess.run([str(cli), "ptr=1", "item_db_source=local", *options],
                                    cwd=work, capture_output=True, timeout=45,
                                    text=True, encoding="utf-8", errors="replace")
            log = result.stdout + "\n" + result.stderr
            require(result.returncode == 0 and "Unknown option" not in log,
                    f"CLI exit {result.returncode} {log[-500:]}")
            return log

        def run(seconds, *args, iterations=1, seed=777):
            common = ("threads=1", f"iterations={iterations}", "fixed_time=1",
                      "vary_combat_length=0", f"max_time={seconds}", f"seed={seed}")
            name = Path(work) / f"result-{next(runs)}.json"
            mode = "debug=1" if iterations == 1 else "report_details=1"
            log = execute(*common, mode, *args, f"json={name.name}")
            report = json.loads(name.read_text(encoding="utf-8-sig"))
            player = report["sim"]["players"][0]
            for dbc in (report["sim"]["options"]["dbc"], player["dbc"]):
                require(dbc["version_used"] == "PTR" and dbc["PTR"]["wow_version"] == "12.2.0.71569",
                        "unexpected database in report")
            config = dict(arg.split("=", 1) for arg in args)
            actor_class = args[0].split("=")[0]
            require(player["role"] == config["role"] and
                    player["specialization"].lower() == f"{config['spec']} {actor_class}",
                    "unexpected actor role or specialization")
            for slot in ("trinket1", "trinket2"):
                gear = player["gear"].get(slot, {})
                if slot in config:
                    item = config[slot].split(",")[1]
                    require(item in gear["encoded_item"].split(",") and gear["ilevel"] == 280,
                            f"unexpected item or level in {slot}")
                else:
                    require(not gear, f"unexpected gear in {slot}")
            return log if iterations == 1 else report

        try:
            header = execute("spell_query=spell.id=1319390").partition("\n")[0]
            print(header)
            require("12.2.0.71569 PTR" in header, "fixtures target PTR 71569, port and revalidate first")
        except (Inconclusive, OSError, subprocess.TimeoutExpired) as exc:
            print("INCONCLUSIVE", exc)
            return 2
        status = 0
        for test in (*tank_checks(), communicator, warding):
            if args.case and args.case != test.__name__:
                continue
            try:
                passed, evidence = test(run)
                print("PASS" if passed else "FAIL", test.__name__, evidence)
                status = max(status, int(not passed))
            except (Inconclusive, OSError, subprocess.TimeoutExpired, ValueError,
                    KeyError, TypeError, IndexError, AttributeError) as exc:
                print("INCONCLUSIVE", test.__name__, exc)
                status = 2
        return status


if __name__ == "__main__":
    raise SystemExit(main())
