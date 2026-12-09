from models import CheckResult
from validators import DocumentValidator, filled


class RuleEngine:
    def __init__(self, repository):
        self.repo = repository
        self.validator = DocumentValidator()

    def evaluate_applicability(self, profile, rule):
        unknown = False
        for k, expected in rule.conditions.items():
            actual = getattr(profile, k, None)
            if actual is None or actual in ("", "unknown"):
                unknown = True
            elif type(actual) is not type(expected) or actual != expected:
                return 0
        return -1 if unknown else 1

    def result(self, r, status, details="", missing=None):
        return CheckResult(
            r.id,
            r.title,
            r.legal_basis,
            status,
            r.document,
            missing or [],
            details,
            (
                r.recommendation
                if status not in {"PASSED", "NOT_APPLICABLE"}
                else ""
            ),
        )

    def evaluate_rule(self, profile, r, rules):
        a = self.evaluate_applicability(profile, r)
        if a == 0:
            return self.result(
                r,
                "NOT_APPLICABLE",
                "Умови правила не виконуються; поза сферою цієї перевірки.",
            )
        if a == -1:
            return self.result(
                r, "UNKNOWN", "Уточніть характеристики профілю."
            )
        if r.check_type == "manual":
            return self.result(
                r, "MANUAL_REVIEW", "Потрібне професійне оцінювання."
            )
        if r.check_type == "consistency":
            return self.check_consistency(profile, r, rules)
        try:
            doc = self.repo.load_document(r.document)
        except FileNotFoundError:
            return self.result(r, "MISSING", "Не знайдено документа.")
        except (OSError, ValueError, TypeError) as e:
            return self.result(r, "INVALID", f"Помилка читання: {e}")
        if not self.validator.validate_structure(doc):
            return self.result(
                r, "INVALID", "Документ має бути JSON-об’єктом."
            )
        if r.check_type == "exists":
            return self.result(r, "PASSED", "Файл доступний.")
        missing = self.validator.validate_fields(
            doc, self.validator.COMMON + r.required_fields
        )
        types = {k: "str" for k in self.validator.COMMON}
        types.update(r.field_types)
        errors = self.validator.validate_values(
            doc, types, r.ranges
        ) + self.validator.validate_artifacts(doc, self.repo)
        if errors:
            return self.result(r, "INVALID", "; ".join(errors), missing)
        if missing:
            return self.result(
                r,
                "INCOMPLETE",
                "Відсутні або порожні поля: " + ", ".join(missing),
                missing,
            )
        mismatch = []
        for k in ("project_id", "model_version"):
            if not filled(getattr(profile, k)):
                return self.result(r, "UNKNOWN", f"Уточніть {k} у профілі.")
            if doc[k] != getattr(profile, k):
                mismatch.append(f"{k}: {doc[k]} ≠ {getattr(profile,k)}")
        if doc["document_type"] != r.document.removesuffix(".json"):
            mismatch.append("document_type не відповідає назві файла")
        if mismatch:
            return self.result(r, "MISMATCH", "; ".join(mismatch))
        return self.result(r, "PASSED", "Формальні критерії правила виконано.")

    def check_consistency(self, profile, r, rules):
        if not profile.model_version.strip():
            return self.result(
                r, "UNKNOWN", "Не визначено версію моделі у профілі."
            )
        missing = []
        invalid = []
        mismatch = []
        unknown = []
        count = 0
        for other in rules:
            if other.check_type not in {"required_fields", "exists"}:
                continue
            a = self.evaluate_applicability(profile, other)
            if a == -1:
                unknown.append(other.document)
                continue
            if a == 0:
                continue
            try:
                doc = self.repo.load_document(other.document)
            except FileNotFoundError:
                missing.append(other.document)
                continue
            except (OSError, ValueError, TypeError):
                invalid.append(other.document)
                continue
            if not isinstance(doc, dict):
                invalid.append(other.document)
                continue
            count += 1
            for key in ("project_id", "model_version"):
                if not filled(doc.get(key)):
                    missing.append(other.document + ":" + key)
                elif doc[key] != getattr(profile, key):
                    mismatch.append(other.document + ":" + key)
        details = []
        for label, vals in [
            ("Розбіжності", mismatch),
            ("Недоступні відомості", missing),
            ("Некоректні файли", invalid),
            ("Невизначена застосовність", unknown),
        ]:
            if vals:
                details.append(label + ": " + ", ".join(vals))
        status = (
            "MISMATCH"
            if mismatch
            else (
                "INVALID"
                if invalid
                else (
                    "INCOMPLETE"
                    if missing
                    else "UNKNOWN" if unknown or not count else "PASSED"
                )
            )
        )
        return self.result(
            r,
            status,
            "; ".join(details)
            or f"Узгоджено ідентифікатори {count} документів.",
            missing,
        )

    def run_checks(self, profile, rules):
        return [self.evaluate_rule(profile, r, rules) for r in rules]
