from repository import ProjectRepository
from models import ProjectProfile
from rule_engine import RuleEngine
from report_generator import ReportGenerator


class ApplicationController:
    def __init__(self):
        self.repo = None
        self.profile = None
        self.rules = []
        self.report = None
        self.generator = ReportGenerator()

    def load_project(self, path):
        repo = ProjectRepository(path)
        profile = repo.load_profile()
        rules = repo.load_rules()
        self.repo, self.profile, self.rules, self.report = (
            repo,
            profile,
            rules,
            None,
        )
        return profile

    def save_profile(self, data):
        profile = ProjectProfile.from_dict(data)
        self.repo.save_profile(profile)
        self.profile = profile
        self.report = None

    def run_check(self):
        self.profile = self.repo.load_profile()
        self.rules = self.repo.load_rules()
        results = RuleEngine(self.repo).run_checks(self.profile, self.rules)
        self.report = self.generator.generate_report(
            self.profile, results, self.repo.rule_metadata
        )
        self.export_report()
        return self.report

    def export_report(self):
        if not self.report:
            raise ValueError("Спочатку виконайте перевірку.")
        base = self.repo.validate_path("reports/" + self.report["report_id"])
        self.generator.export_json(self.report, base.with_suffix(".json"))
        self.generator.export_html(self.report, base.with_suffix(".html"))
        return base.with_suffix(".html")
