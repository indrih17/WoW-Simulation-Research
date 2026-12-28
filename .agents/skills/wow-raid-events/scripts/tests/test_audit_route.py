from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from audit_route import compare, mapping, read_key, read_trace, reconcile

# Synthetic v22 rows. No private combat log data.
HEADER = "COMBAT_LOG_VERSION,22,ADVANCED_LOG_ENABLED,1,BUILD_VERSION,12.1.0"
START = 'CHALLENGE_MODE_START,"Test, zone",42,12,10,[]'
END = "CHALLENGE_MODE_END,42,1,10,12345"
HIT = ('SPELL_DAMAGE,Player-a,"One, Two",0x511,0,Creature-a,"Target",0xa48,0,77,Test,1,'
       'Creature-a,0,90,100,' + '0,' * 15 + '10,12,-1,1,0,0,0,nil,nil,nil')


def fixture():
    return [f"1/2/2026 00:00:0{i}.0103  {event}\n" for i, event in enumerate(
        [HEADER, START, HIT, HIT.replace("0x511", "0xa48"), HIT.replace("0xa48", "0xa18"), END])]


class AuditTests(unittest.TestCase):
    def test_clock_affiliation_and_flag_change(self):
        hits, duration, meta = read_key(fixture())
        self.assertEqual(duration, 4000)
        self.assertEqual(hits, {"Creature-a": (1000, 1000)})
        self.assertEqual(meta["last_nonhostile_ms"], {"Creature-a": 3000})
        self.assertEqual(read_key(fixture(), include_late=True)[0]["Creature-a"], (1000, 3000))

    def test_boundary_validation(self):
        rows = fixture()
        for case in (rows[:-1], rows + rows, rows[1:], [r.replace(",42,1,", ",42,0,") for r in rows],
                     [r.replace("VERSION,22", "VERSION,21") for r in rows]):
            with self.assertRaises(ValueError):
                read_key(case)
        self.assertEqual(read_key(rows + rows, 2), read_key(rows))

    def test_cleanup_and_bad_trace(self):
        trace = ["1.000 Enemy 'Anchor' summons A1 for 2.000s.",
                 "3.000 Enemy 'Anchor' dismisses A1",
                 "3.000 Enemy 'Anchor' dismisses A1",
                 "4.000 Enemy 'Anchor' dismisses A1", "DPS Ranking:"]
        self.assertEqual(read_trace(trace, 4000), {"A1": (1000, 3000)})
        for bad in (trace[:-1], trace[1:], trace * 2, trace[:1] + ["4.000 other", "DPS Ranking:"]):
            with self.assertRaises(ValueError):
                read_trace(bad, 4000)
        with self.assertRaises(ValueError):
            read_trace(trace, 4500)

    def test_signed_cancellation(self):
        result = compare({"a": (0, 2000)}, {"a": (1000, 3000)}, 4000)
        self.assertEqual(result["target_seconds"], [2, 2])
        self.assertEqual(result["zero_target_seconds"], [2, 2])
        self.assertEqual(result["absolute_target_seconds"], 2)
        self.assertEqual(result["equal_count_pct"], 50)

    def test_membership_overlap_point_and_missing(self):
        hits = {"a": (0, 3000), "b": (1000, 2000), "c": (3500, 3500)}
        sim = {"A1": (0, 3000), "B1": (1000, 2400)}
        names = {"a": "A1", "b": "B1"}
        result = reconcile(hits, sim, 4000, names, {"a": 1, "b": 2})
        self.assertEqual(result["point_only"], ["c"])
        self.assertEqual(result["log_only"], {"c": (3500, 3500)})
        self.assertEqual(result["all"]["absolute_target_seconds"], 0.4)
        self.assertEqual(len(result["pull_proxies"]), 1)
        self.assertEqual(result["ledger_pulls"][1]["duration_delta_ms"], 400)
        with self.assertRaises(ValueError):
            reconcile(hits, sim, 4000, {"a": "A1"})

    def test_map_formats_and_ambiguity(self):
        names, pulls = mapping(Path(__file__).resolve().parents[2] / "assets/example-timeline.json")
        self.assertEqual(len(names), 5)
        self.assertEqual(set(pulls.values()), {1, 2})
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "route.simc"
            event = "# GUID Creature-a; synthetic\nraid_events+=/adds,name=A,count=1\n"
            path.write_text(event, encoding="utf-8")
            self.assertEqual(mapping(path), ({"Creature-a": "A1"}, None))
            for bad in (event * 2, event.replace("count=1", "count=2"), event.splitlines()[1]):
                path.write_text(bad, encoding="utf-8")
                with self.assertRaises(ValueError):
                    mapping(path)
