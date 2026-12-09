from dataclasses import asdict
from collections import Counter
from datetime import datetime, timezone
from uuid import uuid4
from html import escape
from models import STATUSES, AUTOMATED
from repository import write_json


class ReportGenerator:
    def calculate_completeness(self, results):
        total = sum(r.status in AUTOMATED for r in results)
        passed = sum(r.status == "PASSED" for r in results)
        return round(passed / total * 100, 2) if total else None

    def generate_report(self, profile, results, metadata):
        counts = Counter(r.status for r in results)
        warnings = [
            "Формальні перевірки вибраних документів; не юридичний висновок і не сертифікація. Категорія ризику задається користувачем."
        ]
        if profile.risk_level == "prohibited":
            warnings.append(
                "Позначено заборонену практику: підготовка документації не усуває заборони. Необхідний правовий аналіз."
            )
        if profile.risk_level != "high" or profile.operator_role != "provider":
            warnings.append(
                "Основний набір правил охоплює високоризикові системи постачальника. Інші обов’язки не оцінюються."
            )
        if profile.article_50_applicable is not False:
            warnings.append(
                "Застосовність статті 50 потребує окремого аналізу; спеціальні перевірки статті 50 не реалізовані."
            )
        if profile.lifecycle_stage in {"development", "testing"}:
            warnings.append(
                "Поточна стадія — підготовка проєкту. Пропуски не є автоматично встановленими порушеннями."
            )
        return {
            "report_id": datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
            + "_"
            + uuid4().hex[:8],
            "created_at": datetime.now(timezone.utc).isoformat(),
            "project": asdict(profile),
            "ruleset": metadata.copy(),
            "summary": {
                "total": len(results),
                "automated": sum(counts[s] for s in AUTOMATED),
                "passed": counts["PASSED"],
                "completeness_pct": self.calculate_completeness(results),
                "counts": {s: counts[s] for s in STATUSES},
            },
            "warnings": warnings,
            "results": [asdict(r) for r in results],
        }

    def export_json(self, report, path):
        write_json(path, report)

    def export_html(self, report, path):
        from pathlib import Path

        e = lambda s: escape(str(s), quote=True)
        rows = "".join(
            "<tr>"
            + "".join(
                f"<td>{e(v)}</td>"
                for v in [
                    r["rule_id"],
                    r["title"],
                    r["legal_basis"].get("article", ""),
                    STATUSES[r["status"]],
                    r["document"],
                    r["details"],
                    r["recommendation"],
                ]
            )
            + "</tr>"
            for r in report["results"]
        )
        s = report["summary"]
        score = (
            "не обчислено"
            if s["completeness_pct"] is None
            else f"{s['completeness_pct']:.2f}%"
        )
        warns = "".join(f"<p>{e(x)}</p>" for x in report["warnings"])
        counts = " · ".join(
            f"{e(STATUSES[k])}: {v}" for k, v in s["counts"].items()
        )
        content = f"""<!DOCTYPE html><html lang="uk"><meta charset="utf-8"><title>Звіт AI Governance</title><style>body{{font:15px system-ui,sans-serif;color:#182d40;margin:36px}}h1{{color:#183f59}}table{{border-collapse:collapse;width:100%}}td,th{{padding:9px;border:1px solid #bccbd5;text-align:left;vertical-align:top}}th{{background:#e7eef4}}tr:nth-child(even){{background:#f7f9fb}}.warning{{background:#f1f4f7;padding:12px}}@media print{{body{{margin:8mm}}}}</style><h1>Звіт про перевірку документації</h1><p>Проєкт: {e(report['project']['system_name'])} ({e(report['project']['project_id'])}) · версія {e(report['project']['model_version'])}</p><p>Звіт: {e(report['report_id'])} · {e(report['created_at'])}</p><p>Редакція правил: {e(report['ruleset']['version'])} · SHA-256: {e(report['ruleset']['sha256'])}</p><h2>Повнота формальних перевірок: {e(score)}</h2><p>Пройдено {s['passed']} з {s['automated']} автоматизованих; всього правил: {s['total']}</p><p>{counts}</p><div class="warning">{warns}</div><h2>Результати та рекомендації</h2><table><thead><tr><th>Код</th><th>Правило</th><th>Стаття</th><th>Статус</th><th>Файл</th><th>Пояснення</th><th>Рекомендація</th></tr></thead><tbody>{rows}</tbody></table></html>"""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
