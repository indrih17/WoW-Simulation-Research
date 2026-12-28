"""Synthetic advanced v22, trace, budget and statistical controls."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_route import read_key, read_trace, static_windows
from build_route import generate
from compare_runs import compare, extract, sample
from log_checks import completeness, parse_row
from observations import Evidence
from reconstruct_route import reconstruct
from verify_run import budget, verify
from test_absorbs import SPELL
from test_observations import A, B, DEATH, log


def phase_doc(conflict=False):
    buff = 'SPELL_AURA_APPLIED,Creature-a,B,0xa48,0,Creature-a,A,0xa48,0,55,Phase,1,BUFF'
    miss = 'SPELL_MISSED,Player-a,A,0x511,0,Creature-a,B,0xa48,0,77,Hit,1,IMMUNE'
    rows = log((2, B), (6, A), (11, buff), (12, miss), (13, A if conflict else B),
               (19, buff.replace("APPLIED", "REMOVED")), (26, A), (56, B))
    doc = reconstruct(rows, immune_auras=[55])
    doc["targets"][1]["kind"] = "boss"
    return doc


class CleuTests(unittest.TestCase):
    def test_quotes_fields_and_line(self):
        for name in (r'G \"Q\", \B', r'G ""Q"", \B'):
            row = parse_row(A.replace("One, Two", name), 82)
            self.assertEqual(row[2], r'G "Q", \B')
            self.assertEqual(row[9], "77")
        for bad in (A[:60], A.replace('Two"', 'Two"bad'), A.replace("0x511", "oops"),
                    A.replace(",77,", ",bad,"), A.replace(",10,12,-1,", ",10,12,15,")):
            with self.assertRaisesRegex(ValueError, "line 82"):
                parse_row(bad, 82)

    def test_late_mirror_bounded_unique_and_consumed(self):
        landed = A.replace("SPELL_DAMAGE", "SWING_DAMAGE_LANDED").replace(",77,Test,1", "")
        landed = landed.replace(",90,100", ",0,100")
        swing = landed.replace("_LANDED", "").replace(",Creature-a,0,0,100", ",Player-a,0,0,100")
        def key(*events):
            data = log(*[(2, r) for _, r in events])
            for i, (stamp, _) in enumerate(events, 2):
                data[i] = data[i].replace(".0103", f".{stamp:03}3")
            return data
        start = (10, swing)
        death = (19, DEATH)
        end = (24, landed)
        doc = reconstruct(key(start, death, end), player="self")
        self.assertEqual(doc["key"]["late_swing_mirrors"][0]["lines"], [3, 5])
        self.assertEqual(doc["point_only"][0]["start"], 1)
        self.assertEqual(doc["point_only"][0]["contact"]["player_hp"], 10)
        for events in ((start, start, death, end), (start, death, end, end),
                       (start, death, (61, landed)), (start, death, (24, landed.replace("10,12", "9,12"))),
                       (start, death, (24, A)), (start, death, (24, A.replace("0xa48", "0xa18")))):
            with self.assertRaisesRegex(ValueError, "after death"):
                read_key(key(*events), include_late=True)

    def test_boundary_and_explicit_encounters(self):
        self.assertEqual(completeness(1000, 1000, [], 4)["status"], "unchecked")
        self.assertIn("timer_discrepancy", completeness(1902525, 946155, [], 5)["flags"])
        events = [dict(id=11, event="ENCOUNTER_START", ms=2744, success=False)]
        self.assertEqual(completeness(1, 1, events, 5)["flags"], ["unclosed_encounter", "early_encounter"])
        doc = reconstruct(log((2, A), (4, A)), expected=[11])
        with self.assertRaisesRegex(ValueError, "completeness"):
            generate(doc, observed=True)
        self.assertIn("PARTIAL", generate(doc, observed=True, fragment=True))

    def test_affiliated_sources_and_player(self):
        pet = B.replace("Player-a", "Pet-b")
        rows = log((2, pet), (3, SPELL), (4, A), (5, A.replace("SPELL_", "SPELL_PERIODIC_")), (6, pet))
        group = reconstruct(rows, player="self", procs=[77])
        self.assertEqual(group["targets"][0]["contact"]["affiliated_nonplayers"], ["Pet-b"])
        self.assertEqual(group["unobserved_by_player"], ["Creature-b"])
        player = reconstruct(rows, player="self", access="player", procs=[77])
        one, = player["targets"]
        self.assertEqual(one["player_ms"], [2000, 4000])
        self.assertEqual(one["contact"]["player_absorbed"], 50)
        self.assertEqual(set(one["contact"]["player_attacks"]),
                         {"direct", "declared_proc", "periodic", "unresolved", "absorbed"})
        with self.assertRaises(ValueError):
            reconstruct(rows, access="player")

    def test_haste_pairs(self):
        ev = Evidence("Player-a", [1243972])
        for a,b,spell in [(0, 40000, 32182), (50000, 90000, 1243972),
                          (100000, 140011, 32182), (150000, 175261, 32182)]:
            for t,op in [(a, "APPLIED"), (b, "REMOVED")]:
                ev.auras.append(dict(recipient="Player-a", source="Player-b", spell_id=spell,
                                     ms=t, event="SPELL_AURA_"+op))
        self.assertEqual(ev.bloodlust(180000), ([0, 100], "review"))
        self.assertEqual([x["status"] for x in ev.pairs],
                         ["fixed_40s_proxy", "drums_unmodeled", "fixed_40s_proxy", "duration_review"])


class ValidationTests(unittest.TestCase):
    def test_immune_evidence_and_trace(self):
        doc = phase_doc()
        text = generate(doc, True, True)
        self.assertEqual(text.count("enemy=Observed002_P01"), 1)
        self.assertNotIn("enemy=Observed002_P01", generate(phase_doc(True), True, True))
        with self.assertRaises(ValueError):
            generate(doc, False, True)
        with self.assertRaisesRegex(ValueError, "transitions"):
            read_trace(["58.000 done", "DPS Ranking:"], 58000, static=static_windows(doc))
        phase, = doc["targets"][1]["phase_evidence"]
        for field,value in (("positive_records", 1), ("start_ms", 0), ("approved", 1),
                            ("immune_records", 0)):
            old = phase[field]
            phase[field] = value
            with self.assertRaises(ValueError):
                generate(doc, True, True)
            phase[field] = old

    def test_budget_cycles_and_healing(self):
        row = dict(contact=dict(group_hp=6, external_hp=1, heal_allowance=5, max_hp_samples=[10]))
        c = dict(status="balanced", total=18, shield_id=1, initial=20, remaining=2,
                 applied_ms=0, removed_ms=5)
        events = [(1, "A", 30), (5, "B", 24)]
        b = budget(row, [c, dict(c, applied_ms=5, removed_ms=10)], events)
        self.assertEqual((b["observed_damage"], b["snapshot_allowance"], b["simulated"]), (43,55,54))
        self.assertEqual(b["cycles"][1]["by_source"], {"B": 24})
        self.assertIn("above full shields plus observed HP damage", b["warnings"])
        self.assertIsNone(budget(row, [dict(c, status="incomplete")], events)["snapshot_allowance"])
        with self.assertRaises(ValueError):
            budget(row, [dict(c, remaining=1)], events)

    def test_roles_buffs_and_totals(self):
        doc = reconstruct(log((2, A), (5, A)))
        doc["targets"][0]["kind"] = "boss"
        doc["bloodlust"] = [1]
        cd = {k:dict(count=1, mean=v) for k,v in (("dps", 1), ("prioritydps", 1), ("fight_length", 58))}
        player = dict(name="P", collected_data=cd, buffs=[dict(name="bloodlust", start_count=1)])
        sim = dict(options=dict(log=True, iterations=1), players=[player],
                   raid_events=[dict(type="adds", name="Observed001_P01")])
        trace = ["1.000 Enemy 'X' summons Observed001_P011 for 3.000s.",
                 "1.000 Player 'P' gains Buff 'bloodlust' (value=0.3, duration=40)",
                 "2.000 Player 'P' hits Enemy 'X_Observed001_P011' for 58 fire damage",
                 "4.000 Enemy 'X' dismisses Observed001_P011",
                 "41.000 Player 'P' loses Buff 'bloodlust'", "58.000 done", "DPS Ranking:"]
        self.assertFalse(verify(doc, trace, dict(sim=sim))["issues"])
        del cd["prioritydps"]
        trace[1] = trace[1].replace("0.3", "0.15")
        r = verify(doc, trace, dict(sim=sim), {"P":{"other":[0]}}, roles=[])
        self.assertIsNone(r["players"]["P"]["prioritydps"])
        self.assertEqual(len(r["issues"]), 4)
        cd["dps"]["count"] = 2
        self.assertTrue(any("sample" in i for i in verify(doc, trace, dict(sim=sim))["issues"]))

    @unittest.skipUnless(os.environ.get("SIMC_EXE"), "set SIMC_EXE for a live CLI check")
    def test_static_boss_cli(self):
        doc = phase_doc()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root/"overlay.simc").write_text(generate(doc, True, True), encoding="utf-8")
            cmd = [str(Path(os.environ["SIMC_EXE"]).resolve()), "druid=Probe", "spec=guardian",
                   "level=90", "actions.precombat=bear_form", "actions=thrash,if=time>0", "overlay.simc", "iterations=1",
                   "threads=1", "seed=55123", "log=1", "json2=run.json"]
            run = subprocess.run(cmd, cwd=root, capture_output=True, timeout=60)
            self.assertEqual(run.returncode, 0, (run.stderr+run.stdout)[:500])
            result = verify(doc, run.stdout.decode().splitlines(), json.loads((root/"run.json").read_bytes()))
            self.assertFalse(result["issues"])
            phase, = result["phases"]
            self.assertEqual(phase["during"], 0)
            self.assertTrue(phase["before"] and phase["after"] and phase["other_during"])


class RepeatTests(unittest.TestCase):
    def test_extract_and_build_controls(self):
        dbc = dict(version_used="Live", Live=dict(wow_version="1", hotfix_hash="x"))
        options = dict(seed=17, fixed_time=True, dbc=dbc)
        cd = dict(fight_length=dict(min=10, max=10, count=3),
                  dps=dict(count=3, mean=50, mean_std_dev=2),
                  action_sequence=[dict(name="probe", time=2, target="A")])
        player = dict(name="P", specialization="test", role="tank", level=90, race="test",
                      gear={}, talents="t", dbc=dbc, collected_data=cd)
        sim = dict(players=[player], options=options, raid_events=[dict(type="adds", name="A")])
        doc = dict(git_revision="rev", sim=sim)
        self.assertEqual(extract(doc, "P", ["probe"])["exported_sequence"], {"probe":[[2,"A"]]})
        for field,value in (("seed", 0), ("fixed_time", False), ("log", True)):
            with self.assertRaises(ValueError):
                extract(dict(doc, sim=dict(sim, options=dict(options, **{field:value}))), "P")
        cd["dps"]["count"] = 2
        with self.assertRaises(ValueError):
            extract(doc, "P")

    def test_repeats(self):
        def run(seed, mean):
            stats = sample(dict(count=20, mean=mean, mean_std_dev=1))
            return dict(engine=["v"], settings="fixed", events="e", seed=seed, samples={"dps":stats})
        first = (run(1,100),run(2,110))
        second = (run(3,100),run(4,110))
        metrics = compare([first,second])["builds"][0]["metrics"]
        self.assertEqual(metrics["dps"]["status"], "replicated")
        self.assertAlmostEqual(metrics["dps"]["pooled"]["ci95"][0], 10-1.96)
        self.assertEqual(metrics["prioritydps"]["status"], "unavailable")
        result = compare([first,second[::-1]])["builds"][0]["metrics"]["dps"]
        self.assertEqual(result["status"], "not_replicated")
        for pairs in ([first, first], [(first[0],dict(first[1],engine=["v2"]))],
                      [first, (second[0], dict(second[1], events="changed"))]):
            with self.assertRaises(ValueError):
                compare(pairs)
        with self.assertRaises(ValueError):
            sample(dict(count=2, mean=math.nan, mean_std_dev=0))
