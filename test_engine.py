import unittest, tempfile, shutil
from pathlib import Path
from dataclasses import replace
from repository import BASE, ProjectRepository, read_json, write_json
from rule_engine import RuleEngine
from validators import filled
from controller import ApplicationController
from report_generator import ReportGenerator
from models import ControlRule


class EngineTests(unittest.TestCase):
    def test_all_demo_expected(self):
        expected = read_json(BASE / "projects/expected_statuses.json")
        for name, statuses in expected.items():
            with self.subTest(project=name):
                repo = ProjectRepository(BASE / "projects" / name)
                rules = repo.load_rules()
                result = RuleEngine(repo).run_checks(
                    repo.load_profile(), rules
                )
                self.assertEqual(
                    {r.rule_id: r.status for r in result}, statuses
                )
                self.assertEqual(len(result), 15)

    def test_reports(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "demo"
            shutil.copytree(BASE / "projects/demo_missing", p)
            c = ApplicationController()
            c.load_project(p)
            r = c.run_check()
            self.assertEqual(r["summary"]["completeness_pct"], 73.33)
            self.assertEqual(r["summary"]["passed"], 11)
            self.assertTrue(
                (p / "reports" / (r["report_id"] + ".html")).is_file()
            )
            self.assertEqual(
                read_json(p / "reports" / (r["report_id"] + ".json")), r
            )
            r2 = c.run_check()
            self.assertNotEqual(r["report_id"], r2["report_id"])

    def test_zero_false_filled(self):
        self.assertTrue(filled(0))
        self.assertTrue(filled(False))
        self.assertFalse(filled(" "))
        self.assertFalse(filled({}))
        self.assertFalse(filled({"a": None}))

    def test_path_security(self):
        repo = ProjectRepository(BASE / "projects/demo_complete")
        for p in ["../outside", "C:/Windows", "/etc/passwd", "..\\outside"]:
            with self.assertRaises(ValueError):
                repo.validate_path(p)

    def test_manual(self):
        repo = ProjectRepository(BASE / "projects/demo_complete")
        rules = repo.load_rules()
        r = replace(rules[0], check_type="manual")
        self.assertEqual(
            RuleEngine(repo)
            .evaluate_rule(repo.load_profile(), r, rules)
            .status,
            "MANUAL_REVIEW",
        )

    def test_unknown_training(self):
        repo = ProjectRepository(BASE / "projects/demo_complete")
        rules = repo.load_rules()
        p = replace(repo.load_profile(), training_data_used=None)
        r = RuleEngine(repo).run_checks(p, rules)
        self.assertEqual(r[3].status, "UNKNOWN")
        self.assertEqual(r[-1].status, "UNKNOWN")

    def test_not_applicable_training(self):
        repo = ProjectRepository(BASE / "projects/demo_complete")
        rules = repo.load_rules()
        p = replace(repo.load_profile(), training_data_used=False)
        r = RuleEngine(repo).run_checks(p, rules)
        self.assertEqual(r[3].status, "NOT_APPLICABLE")
        self.assertEqual(r[-1].status, "PASSED")

    def test_forbidden(self):
        repo = ProjectRepository(BASE / "projects/demo_complete")
        rules = repo.load_rules()
        p = replace(repo.load_profile(), risk_level="prohibited")
        r = RuleEngine(repo).run_checks(p, rules)
        report = ReportGenerator().generate_report(p, r, repo.rule_metadata)
        self.assertIsNone(report["summary"]["completeness_pct"])
        self.assertTrue(any("заборонену" in x for x in report["warnings"]))

    def test_bad_rules(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "rules.json"
            raw = read_json(BASE / "rules/ai_act_rules.json")
            raw["rules"].append(raw["rules"][0])
            write_json(p, raw)
            with self.assertRaises(ValueError):
                ProjectRepository(
                    BASE / "projects/demo_complete", p
                ).load_rules()

    def test_bad_field_and_artifact(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "demo"
            shutil.copytree(BASE / "projects/demo_complete", p)
            f = p / "documents/testing_report.json"
            raw = read_json(f)
            raw["results"]["accuracy"] = 1.5
            raw["artifact_refs"] = ["../outside"]
            write_json(f, raw)
            repo = ProjectRepository(p)
            rules = repo.load_rules()
            r = RuleEngine(repo).run_checks(repo.load_profile(), rules)[6]
            self.assertEqual(r.status, "INVALID")


if __name__ == "__main__":
    unittest.main(verbosity=2)
