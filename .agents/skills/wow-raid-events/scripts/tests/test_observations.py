import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SCRIPTS))
from audit_route import compare, read_key, read_trace
from build_route import generate, validate
from compare_results import compare as compare_results
from observations import Evidence, missing_impact
from reconstruct_route import reconstruct, npc_id
from test_absorbs import SWING, SPELL
from test_audit_route import START, END, HEADER, HIT

A = HIT + ",77,Test,1"
B = A.replace("Creature-a", "Creature-b")
GAIN = 'SPELL_AURA_APPLIED,Player-b,B,0x512,0,Player-a,A,0x511,0,32182,Test,1,BUFF'
LOSS = GAIN.replace("APPLIED", "REMOVED")
DEATH = 'UNIT_DIED,nil,nil,0,0,Creature-a,Target,0xa48,0'


def log(*events):
    rows = [(0, HEADER), (1, START), *events, (59, END)]
    return [f"1/2/2026 00:00:{t:02}.0103  {event}\n" for t, event in rows]


class ObservationTests(unittest.TestCase):
    def test_round_trip_proxy(self):
        rows = log((2, GAIN), (3, SWING), (4, A), (5, SPELL), (6, DEATH),
                   (7, B), (9, B), (42, LOSS))
        doc = reconstruct(rows, player="self")
        self.assertEqual(len(doc["pull_proxies"]), 2)
        self.assertEqual(doc["bloodlust"], [1])
        self.assertEqual(doc["player_guid"], "Player-a")
        a = doc["targets"][0]
        self.assertEqual(a["damage_ms"], (3000, 3000))
        self.assertEqual(a["absorption_ms"], (2000, 4000))
        self.assertEqual(a["absorbed"], 70)
        self.assertEqual(a["death_ms"], [5000])
        self.assertEqual((a["start"], a["end"]), (2, 4))
        with self.assertRaisesRegex(ValueError, "review"):
            generate(doc)
        text = generate(doc, exact=True, observed=True)
        self.assertEqual(text.count("raid_events+=/adds"), 2)
        self.assertNotIn("type=add_boss", text)
        self.assertIn("buff_name=bloodlust", text)
        del doc["model"]
        with self.assertRaises(ValueError):
            validate(doc)

    def test_points_and_chain(self):
        c = A.replace("Creature-a", "Creature-c")
        doc = reconstruct(log((2, A), (3, B), (4, c), (5, A), (6, B)))
        self.assertEqual(len(doc["targets"]), 2)
        self.assertEqual(len(doc["pull_proxies"]), 1)
        self.assertEqual(doc["point_only"][0]["guid"], "Creature-c")
        with self.assertRaises(ValueError):
            generate(reconstruct(log((2, A))), observed=True)
        self.assertIsNone(npc_id("Creature-a"))
        self.assertEqual(npc_id("Vehicle-0-1-2-3-45-000A"), 45)

    def test_no_player_and_invalid_player(self):
        rows = log((2, GAIN), (3, A), (42, LOSS))
        data = reconstruct(rows)
        self.assertEqual(len(data["bloodlust_events"]), 2)
        self.assertEqual(data["bloodlust"], [])
        with self.assertRaises(ValueError):
            reconstruct(rows, player="Player-x")
        with self.assertRaises(ValueError):
            reconstruct(log((2, A), (3, B.replace("Player-a", "Player-x"))), player="self")

    def test_ambiguous_lust_or_missing_removal(self):
        for extra in ([], [(5, LOSS)], [(4, GAIN.replace("APPLIED", "REFRESH")), (42, LOSS)],
                      [(3, GAIN), (42, LOSS)]):
            doc = reconstruct(log((2, GAIN), (3, A), *extra), player="self")
            self.assertEqual(doc["bloodlust"], [])
            self.assertEqual(doc["bloodlust_status"], "review")

    def test_selected_build(self):
        lines = log((2, A))
        later = lines[0].replace("12.1.0", "12.1.1")
        self.assertEqual(read_key(lines + [later])[2]["build"], "12.1.0")
        with self.assertRaises(ValueError):
            read_key(lines[:-1] + [later, lines[-1]])

    def test_pre_invulnerability_hit(self):
        hits = []
        read_trace(["0.000 Player 'P' hits Enemy 'Anchor' for 5.000 physical damage (hit)",
                    "0.000 Player 'P' hits Enemy 'Anchor' for 0.000 physical damage (hit)",
                    "1.000 Enemy 'Anchor' summons A1 for 2.000s.",
                    "1.001 Player 'P' hits Enemy 'Anchor_A1' for 1.000 physical damage (hit)",
                    "3.000 Enemy 'Anchor' dismisses A1", "DPS Ranking:"], 3000, hits)
        self.assertEqual(hits, [["Anchor", 0, 5.0]])

    def test_swapped_identities_and_half_open_end(self):
        result = compare({"a": (0, 1000), "b": (1000, 2000)},
                         {"b": (0, 1000), "a": (1000, 2000)}, 2500)
        self.assertEqual(result["equal_count_pct"], 100)
        self.assertEqual(result["equal_set_pct"], 20)
        self.assertEqual(result["equal_count_wrong_set_seconds"], 2)
        self.assertEqual(result["different_set_seconds"], 2)
        self.assertEqual(result["symmetric_difference_target_seconds"], 4)
        self.assertEqual(result["set_mismatches_ms"],
                         [[0, 1000, ["a"], ["b"]], [1000, 2000, ["b"], ["a"]]])

    def test_player_priority_and_overlap_union(self):
        c = B.replace("Creature-b", "Creature-c").replace("Player-a", "Player-b").replace("0x511", "0x512")
        ev = Evidence("self")
        hits, _, meta = read_key(log((2, SWING), (3, B), (3, SPELL), (4, c), (6, B),
                                     (7, c), (8, SPELL)), evidence=ev)
        result = missing_impact(hits, {"Creature-a": hits["Creature-a"]}, ev, meta,
                                {"Creature-b", "Creature-c"})
        target, = result["targets"]
        self.assertEqual(result["missing_target_seconds"], 6)
        self.assertEqual(target["other_priority_overlap_ms"], 4000)
        self.assertEqual(target["retained_target_overlap_ms"], 4000)
        self.assertTrue(target["absorb_only"])
        self.assertEqual(target["group_absorbed"], 120)
        self.assertTrue(target["player"]["also_on_priority"])
        self.assertEqual(target["player"]["same_ms_multi_target"],
                         [[2000, "77", ["SPELL_ABSORBED"], ["Creature-b"]]])
        with self.assertRaises(ValueError):
            missing_impact(hits, {}, ev, meta, {"absent"})

    def test_pet_swing_and_unknown_priority(self):
        ev = Evidence("Player-a")
        hits, _, meta = read_key(log((2, SWING), (2, SWING.replace("Creature-a", "Creature-b")),
                                     (3, B.replace("Player-a", "Pet-x"))), evidence=ev)
        target = missing_impact(hits, hits, ev, meta, set())["targets"][0]
        self.assertIsNone(target["priority"])
        self.assertEqual(target["player"]["distinct_ms"], 1)
        self.assertEqual(target["player"]["same_ms_multi_target"], [])


class ComparisonSafetyTests(unittest.TestCase):
    def setUp(self):
        self.example = SCRIPTS.parent / "assets/example-comparison.json"
        self.doc = json.loads(self.example.read_text(encoding="utf-8"))

    def test_spell_id(self):
        a, b = self.doc["cases"]
        self.assertFalse(compare_results(self.doc)["spell_id_checked"])
        a["spell_id"] = b["spell_id"] = 0
        self.assertFalse(compare_results(self.doc)["spell_id_checked"])
        a["spell_id"] = b["spell_id"] = 1
        self.assertTrue(compare_results(self.doc)["spell_id_checked"])
        for bad in (None, False, True, 1.0, "1", 2, -1, 0):
            b["spell_id"] = bad
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                compare_results(self.doc)

    def test_each_input_must_have_a_real_schema_and_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "empty.json"
            for version, cases in ((1, []), (True, self.doc["cases"][:1]), (1.0, [])):
                path.write_text(json.dumps({"schema_version": version, "cases": cases}), encoding="utf-8")
                for files in ((path, self.example), (self.example, path)):
                    result = subprocess.run([sys.executable, "-B", str(SCRIPTS / "compare_results.py"),
                                             *map(str, files)], capture_output=True)
                    self.assertEqual(result.returncode, 2)
                    self.assertIn(b"empty.json:", result.stderr)
                    self.assertFalse(result.stdout)
