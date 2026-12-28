import copy
import json
import os
import subprocess
from pathlib import Path
import sys
import shutil
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from build_route import coverage, generate, validate
from compare_results import compare, number
from extract_action import extract
from check_repository import check, check_skill

ASSETS = Path(__file__).resolve().parents[2] / "assets"


class SkillTests(unittest.TestCase):
    def test_real_skill_frontmatter(self):
        self.assertEqual(check_skill(ASSETS.parent / "SKILL.md"), [])


    def test_standalone_copy_and_broken_link(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "wow-raid-events"
            shutil.copytree(ASSETS.parent, destination,
                            ignore=shutil.ignore_patterns(".warcraft-runtime", "__pycache__"))
            self.assertEqual(check(destination), [])
            with (destination / "SKILL.md").open("a", encoding="utf-8") as stream:
                stream.write("\n[Missing](references/missing.md)\n")
            self.assertTrue(any("broken link references/missing.md" in error
                                for error in check(destination)))

    def test_repository_archive_cannot_be_omitted(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            destination = root / ".agents/skills/wow-raid-events"
            shutil.copytree(ASSETS.parent, destination,
                            ignore=shutil.ignore_patterns(".warcraft-runtime", "__pycache__"))
            self.assertIn("original-methodology.md missing", check(root))

    def test_sibling_skill_when_present(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            dev = root / ".agents/skills/simc-dev"
            dev.mkdir(parents=True)
            (dev / "SKILL.md").write_text("---\nname: wrong\ndescription: Test\n---\n", encoding="utf-8")
            errors = check(root)
            self.assertIn("simc-dev: skill folder and name differ", errors)
            self.assertIn("simc-dev: missing skill resource: scripts/preflight.py", errors)

    def test_local_research_workspace_is_not_a_skill(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            sibling = root / ".agents/skills/sandbox"
            sibling.mkdir(parents=True)
            (sibling / "README.md").write_text("[Wiki](../../wiki/Example)", encoding="utf-8")
            self.assertFalse(any("broken link" in error for error in check(root)))
            (sibling / "SKILL.md").write_text("# Example", encoding="utf-8")
            self.assertTrue(any("broken link" in error for error in check(root)))


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.document = json.loads((ASSETS / "example-comparison.json").read_text(encoding="utf-8"))

    def test_synthetic_ratios_and_damage_delta(self):
        result = compare(self.document)
        self.assertAlmostEqual(result["cases"][0]["direct_results_per_execution"], 2.0)
        self.assertAlmostEqual(result["cases"][1]["direct_results_per_execution"], 1.0)
        self.assertAlmostEqual(result["deltas"][0]["damage"]["percent"], -50.0)
        self.assertAlmostEqual(result["deltas"][0]["num_direct_results"]["absolute"], -20.0)

    def test_zero_denominator_is_undefined(self):
        self.document["cases"][0].update(num_executes=0, num_direct_results=0, damage=0)
        result = compare(self.document)
        self.assertIsNone(result["cases"][0]["direct_results_per_execution"])
        self.assertIsNone(result["deltas"][0]["damage"]["percent"])

    def test_sample_mean_not_sum(self):
        self.assertEqual(number({"mean": 2, "sum": 200}, "x"), 2)
        with self.assertRaises(ValueError):
            number({"sum": 200}, "x")

    def test_reject_bad_numbers(self):
        for value in (-1, float("nan"), float("inf"), True, "20", None):
            with self.subTest(value=value), self.assertRaises(ValueError):
                number(value, "x")

    def test_missing_counter_not_zero(self):
        del self.document["cases"][0]["num_direct_results"]
        with self.assertRaises(ValueError):
            compare(self.document)

    def test_reject_incompatible_scopes(self):
        for field in ("owner", "action", "damage_scope"):
            doc = copy.deepcopy(self.document)
            doc["cases"][1][field] = "different"
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare(doc)

    def test_duplicate_labels(self):
        self.document["cases"][1]["label"] = self.document["cases"][0]["label"]
        with self.assertRaises(ValueError):
            compare(self.document)


class RouteTests(unittest.TestCase):
    def setUp(self):
        self.document = json.loads((ASSETS / "example-timeline.json").read_text(encoding="utf-8"))

    def test_custom_event_configuration(self):
        for exact in (True, False):
            options = generate(self.document, exact).splitlines()
            self.assertIn("desired_targets=1", options)
            self.assertFalse(any(line.startswith(("active_enemies=", "fight_style="))
                                 for line in options))

    def test_coverage_across_pull_labels(self):
        targets = self.document["targets"]
        self.assertEqual(coverage(targets), [(5, 37), (50, 170)])
        self.assertIn("# No modeled targets [37, 50)", generate(self.document))
        for start in (36, 37):
            targets[3]["start"] = start
            self.assertEqual(coverage(reversed(targets)), [(5, 170)])
            self.assertEqual(generate(self.document).count("raid_events+=/adds"), 5)

    def test_ambiguous_ledger_fields(self):
        for key, value in (("schema_version", True), ("duration", {"mean": 300}),
                           ("bloodlust", [{"mean": 60}])):
            with self.subTest(key=key), self.assertRaises(ValueError):
                generate({**self.document, key: value})
        self.document["targets"][1]["guid"] = "EXAMPLE-SPAWN-1 "
        with self.assertRaises(ValueError):
            generate(self.document)

    @unittest.skipUnless(os.environ.get("SIMC_EXE"), "set SIMC_EXE to run the engine check")
    def test_simc_route(self):
        exe = Path(os.environ["SIMC_EXE"]).resolve()
        expected = validate(self.document)[1]
        with tempfile.TemporaryDirectory() as tmp:
            for exact in (True, False):
                with self.subTest(exact=exact):
                    route = Path(tmp) / "route.simc"
                    report = route.with_suffix(".json")
                    report.unlink(missing_ok=True)
                    route.write_text(generate(self.document, exact), encoding="utf-8")
                    run = subprocess.run(
                        [str(exe), "druid=RouteSmoke", "spec=guardian", "level=90",
                         "actions.precombat=bear_form", "actions=thrash,if=time>0", route.name,
                         "iterations=1", "threads=1", "seed=71319", "log=1", "json2=route.json"],
                        cwd=tmp, capture_output=True, text=True, encoding="utf-8",
                        errors="replace", timeout=60)
                    self.assertEqual(run.returncode, 0, run.stderr + run.stdout[:500])
                    events = json.loads(report.read_text(encoding="utf-8"))["sim"]["raid_events"]
                    self.assertCountEqual([e["name"] for e in events if e["type"] == "adds"],
                                          [t["simc_name"] for t in expected])
                    self.assertIn("invulnerable", [e["type"] for e in events])
                    lines = run.stdout.splitlines()
                    self.assertFalse(any(" hits Enemy 'Fluffy_Pillow' " in line for line in lines))
                    for target in expected:
                        name = target["simc_name"]
                        for verb, key in (("summons", "start"), ("dismisses", "end")):
                            times = [float(line.split()[0]) for line in lines
                                     if f" {verb} {name}" in line]
                            self.assertTrue(times, (verb, name))
                            if verb == "summons":
                                self.assertEqual(times, [target[key]])
                            elif exact:
                                self.assertEqual(times[0], target[key])
                    for verb, time in (("gains", 60), ("loses", 100)):
                        self.assertEqual([float(line.split()[0]) for line in lines
                                          if f"Player 'RouteSmoke' {verb} Buff 'bloodlust'" in line],
                                         [time])

    def test_exact_windows_and_boss_classification(self):
        text = generate(self.document, exact=True)
        adds = [line for line in text.splitlines() if line.startswith("raid_events+=/adds")]
        self.assertEqual(len(adds), 5)
        self.assertEqual(sum("type=add_boss" in line for line in adds), 1)
        self.assertIn("name=TrashA_P01,timestamps=5", text)
        self.assertIn("duration=30,duration_min=30,duration_max=30", text)
        self.assertNotIn("duration_stddev=1", text)

    def test_default_retains_route_jitter(self):
        text = generate(self.document)
        self.assertEqual(text.count(",duration_stddev=1"), 5)

    def test_chain_pull_duplicate_guid_rejected(self):
        duplicate = copy.deepcopy(self.document["targets"][0])
        duplicate["pull"] = 2
        self.document["targets"].append(duplicate)
        with self.assertRaisesRegex(ValueError, "duplicate GUID"):
            generate(self.document)

    def test_identical_names_collide(self):
        self.document["targets"][1]["name"] = self.document["targets"][0]["name"]
        with self.assertRaisesRegex(ValueError, "collision"):
            validate(self.document)

    def test_invalid_windows(self):
        for start, end in ((10, 10), (12, 5), (-1, 2), (200, 301)):
            doc = copy.deepcopy(self.document)
            doc["targets"][0].update(start=start, end=end)
            with self.subTest(start=start, end=end), self.assertRaises(ValueError):
                generate(doc)

    def test_no_code_injection(self):
        self.document["targets"][0]["name"] = "Trash,raid_events=/stun"
        with self.assertRaises(ValueError):
            generate(self.document)
        self.document["targets"][0]["name"] = "Trash"
        self.document["targets"][0]["evidence"] = "line\nraid_events=/stun"
        with self.assertRaises(ValueError):
            generate(self.document)

    def test_bloodlust_order_and_bounds(self):
        for timestamps in ([60, 60], [80, 20], [300], [-1]):
            doc = copy.deepcopy(self.document)
            doc["bloodlust"] = timestamps
            with self.subTest(timestamps=timestamps), self.assertRaises(ValueError):
                generate(doc)

    def test_long_route_dummy_is_one_start(self):
        self.document["duration"] = 6000
        text = generate(self.document, exact=True)
        self.assertIn("timestamps=0,cooldown=6001,duration=5999.999", text)
        self.assertIn("multiplier=-1,timestamps=5999.998", text)
        self.assertIn("duration_min=5999.999,duration_max=5999.999", text)

    def test_requires_provenance(self):
        del self.document["targets"][0]["evidence"]
        with self.assertRaises(ValueError):
            generate(self.document)


class ExtractionTests(unittest.TestCase):
    def setUp(self):
        self.row = {"name": "example_action",
                    "num_executes": {"mean": 20}, "num_direct_results": {"mean": 40},
                    "actual_amount": {"mean": 10000}, "compound_amount": 11000,
                    "children": [{"name": "example_child", "num_executes": 40,
                                  "num_direct_results": 40, "actual_amount": 1000,
                                  "compound_amount": 1000}]}
        self.report = {"sim": {"players": [{"name": "Player", "stats": [self.row]}]}}

    def test_parent_damage_scope_is_explicit(self):
        result = extract(self.report, "Player", "example_action", "baseline")
        self.assertEqual(result["cases"][0]["damage"], 10000)
        self.assertEqual(result["cases"][0]["damage_scope"], "actual_amount")
        result = extract(self.report, "Player", "example_action", "baseline", "compound_amount")
        self.assertEqual(result["cases"][0]["damage"], 11000)

    def test_child_found_without_double_count(self):
        result = extract(self.report, "Player", "example_child", "baseline")
        self.assertEqual(result["cases"][0]["damage"], 1000)
        self.assertIn(".children[0]", result["cases"][0]["source_json_path"])

    def test_ambiguous_action_rejected(self):
        self.report["sim"]["players"][0]["stats"].append(copy.deepcopy(self.row))
        with self.assertRaises(ValueError):
            extract(self.report, "Player", "example_action", "x")

    def test_missing_action_and_player_rejected(self):
        for player, action in (("Other", "example_action"), ("Player", "unknown")):
            with self.subTest(player=player, action=action), self.assertRaises(ValueError):
                extract(self.report, player, action, "x")

    def test_unsupported_schema_rejected(self):
        with self.assertRaises(ValueError):
            extract({"players": []}, "Player", "example_action", "x")

    def test_omitted_zero_requires_explicit_choice(self):
        del self.row["num_direct_results"]
        with self.assertRaises(ValueError):
            extract(self.report, "Player", "example_action", "x")
        result = extract(self.report, "Player", "example_action", "x", missing_zero=True)
        self.assertEqual(result["cases"][0]["num_direct_results"], 0)
        self.assertEqual(result["cases"][0]["omitted_fields_assumed_zero"], ["num_direct_results"])

    def test_pet_owner_explicit(self):
        self.report["sim"]["players"][0]["stats_pets"] = {"Pet": [copy.deepcopy(self.row)]}
        result = extract(self.report, "Player", "example_action", "x", pet="Pet")
        self.assertEqual(result["cases"][0]["owner"], "Player/pet:Pet")
        self.assertEqual(extract(self.report, "Player", "example_action", "x")["cases"][0]["owner"], "Player")


if __name__ == "__main__":
    unittest.main()
