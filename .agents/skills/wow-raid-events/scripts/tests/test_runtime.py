"""Synthetic iteration, retarget and finite-pool regressions."""
import os
from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from build_route import generate
from check_aoe import analyze, probe, PROBE
from audit_route import read_trace
from replay_budget import crossing, evidence, resize
from test_validation import phase_doc
from test_observations import A, log
from reconstruct_route import reconstruct


def bosses():
    doc = phase_doc()
    doc["targets"][0]["kind"] = "boss"
    return doc


def soft(doc):
    return generate(doc, True, True, preserve_dots=True, apl=PROBE)


class RuntimeTests(unittest.TestCase):
    def test_terminal_guards(self):
        doc = bosses()
        overlay = generate(doc, True, True)
        self.assertIn("duration=57.999,", overlay)
        self.assertEqual(overlay.count("multiplier=-1,timestamps=57.998,"), 2)
        self.assertIn("duration=32.999,", overlay)
        with self.assertRaisesRegex(ValueError, "milliseconds"):
            generate(dict(doc, duration=58.0001), True, True)
        doc["targets"][1]["end"] = 57.999
        with self.assertRaisesRegex(ValueError, "too short"):
            generate(doc, True, True)

    def test_only_interior_phase_is_soft(self):
        overlay = soft(bosses())
        self.assertIn("actions=retarget,target_if=max:target.is_boss&!debuff.vulnerable.up",overlay)
        self.assertIn("actions+=/thrash,if=time>0",overlay)
        self.assertIn("vulnerable,multiplier=-1,target=Observed002_P01,timestamps=10,",overlay)
        self.assertEqual(overlay.count("/invulnerable,target=Observed002_P01"),2)
        with self.assertRaisesRegex(ValueError, "another available boss"):
            soft(phase_doc())
        for apl in (None, "druid=Actor\n"+PROBE, PROBE+PROBE):
            with self.assertRaises(ValueError):
                generate(bosses(),True,True,preserve_dots=True,apl=apl)

    def test_set_identity_including_zero(self):
        lines = ["1.000 Enemy 'X' summons A1 for 2.000s.",
                 "2.000 Player 'Probe' Action 'thrash' (77758) hits Enemy 'X_A1' for 4 physical damage (hit)",
                 "3.000 Enemy 'X' dismisses A1", "4.000 end", "DPS Ranking:"]
        def check(data):
            return analyze(data,4000,[dict(simc_name="A",start=1,end=3)],{})
        self.assertEqual(check(lines)["checked"],1)
        ghost = lines[1].replace("X_A1","X").replace("for 4","for 0")
        issue, = check(lines[:2]+[ghost]+lines[2:])["mismatches"]
        self.assertEqual(issue["extra"],["X"])
        issue, = check([lines[0],ghost]+lines[2:])["mismatches"]
        self.assertEqual((issue["expected"],issue["actual"],issue["missing"]),(1,1,["A1"]))
        with self.assertRaisesRegex(ValueError,"no interior"):
            check([lines[0]]+lines[2:])

    def test_require_zero_multiplier_and_phase_end(self):
        windows = {"Boss": (0,4000,[(1000,2000)])}
        trace = ["1.000 Enemy 'Boss' gains Buff 'vulnerable' (value=-1, duration=1)",
                 "2.000 Enemy 'Boss' loses Buff 'vulnerable'", "4.000 end", "DPS Ranking:"]
        self.assertEqual(read_trace(trace,4000,static=windows,preserve_dots=True),{"Boss":(0,4000)})
        for bad in ([trace[0].replace("-1","-0.8")]+trace[1:],trace[:1]+trace[2:]):
            with self.assertRaises(ValueError):
                read_trace(bad,4000,static=windows,preserve_dots=True)

    @unittest.skipUnless(os.environ.get("SIMC_EXE"), "set SIMC_EXE to run the CLI")
    def test_later_iteration(self):
        report = probe(Path(os.environ["SIMC_EXE"]),phase_doc(),3)
        self.assertTrue(report["passed"],report)
        self.assertEqual([x["iteration"] for x in report["runs"]],[1,3])
        self.assertTrue(all(all(check.values()) for r in report["runs"]
                            for check in r["iteration_guards"].values()))


class BudgetTests(unittest.TestCase):
    def setUp(self):
        self.contact = dict(group_hp=1, hp_events=[[5000,"Player-a",1]], player_hp=1,
                            external_hp=0, affiliated_nonplayers=[], heal_allowance=0,
                            player_absorbed=40, max_hp_samples=[100])
        self.row = dict(guid="abc", simc_name="A", group_ms=[1000,5000], start=1,
                        end=5, death_ms=[5010], contact=self.contact, absorbed=100)
        self.cycle = dict(target="abc",status="balanced",remaining=0,initial=100,total=100,
                          group_total=100,applied_ms=900,removed_ms=5000,
                          records=[[1000,"Player-b","22",60],[5000,"Player-a","22",40]])

    def test_replacement_and_tie(self):
        pool = evidence(self.row,[self.cycle],"Player-a")
        self.assertEqual(pool["others"],[(1000,60)])
        self.assertEqual(crossing(pool,[])["unspent"],41)
        self.assertEqual(crossing(pool,[(1000,"Probe",41)])["end"],1001)
        hit = crossing(pool,[(2000,"Probe",45)])
        self.assertEqual((hit["end"],hit["excess_at_crossing"]),(2001,4))
        with self.assertRaises(ValueError):
            crossing(pool,[(2500,"Probe",float("nan"))])

    def test_require_complete_evidence(self):
        for bad in ([self.cycle,self.cycle], [dict(self.cycle,status="mismatch")],
                    [dict(self.cycle,group_total=99)], [dict(self.cycle,records=[])], []):
            with self.assertRaises(ValueError):
                evidence(self.row,bad,"Player-a")
        for patch in (dict(heal_allowance=5),dict(affiliated_nonplayers=["Pet-b"]),
                      dict(player_hp=0),dict(hp_events=[[5001,"Player-a",1]])):
            with self.assertRaises(ValueError):
                evidence(dict(self.row,contact=dict(self.contact,**patch)),[self.cycle],"Player-a")

    def test_hp_only(self):
        hit = A.replace("Creature-a","Creature-0-1-2-3-99-001")
        doc = reconstruct(log((2,hit),(3,hit)),player="self",budget_npcs=[99])
        self.assertEqual(doc["targets"][0]["contact"]["hp_events"],
                         [[1000,"Player-a",10],[2000,"Player-a",10]])
        row = dict(self.row,absorbed=0,contact=dict(self.contact,player_absorbed=0,max_hp_samples=[1]))
        self.assertEqual(evidence(row,[],"Player-a")["budget"],1)
        row["contact"]["max_hp_samples"] = [5]
        with self.assertRaises(ValueError):
            evidence(row,[],"Player-a")

    def test_window_rewrite(self):
        line = "raid_events+=/adds,name=A,first=1,count=1,duration=4,duration_min=4,duration_max=4\n"
        pools = {"abc":evidence(self.row,[self.cycle],"Player-a")}
        other = line.replace("name=A","name=B")
        self.assertEqual(resize(line+other,pools,{"abc":3500}),line.replace("=4","=2.5")+other)
        for bad in (line+line,other,line.replace("count=1","count=2"),line.replace("first=1","first=2")):
            with self.assertRaises(ValueError):
                resize(bad,pools,{"abc":3500})
        with self.assertRaises(ValueError):
            resize(line,pools,{"abc":5001})
