import math
from datetime import date

ABSENT = object()


def get_field(obj, path):
    for key in path.split("."):
        if not isinstance(obj, dict) or key not in obj:
            return ABSENT
        obj = obj[key]
    return obj


def filled(v):
    if v is ABSENT or v is None:
        return False
    if isinstance(v, str):
        return bool(v.strip())
    if isinstance(v, dict):
        return bool(v) and any(filled(x) for x in v.values())
    if isinstance(v, list):
        return bool(v) and any(filled(x) for x in v)
    return True


class DocumentValidator:
    COMMON = [
        "document_id",
        "project_id",
        "document_type",
        "document_version",
        "model_version",
        "created_at",
        "updated_at",
        "author",
    ]

    def validate_structure(self, doc):
        return isinstance(doc, dict)

    def validate_fields(self, doc, fields):
        return [
            f for f in dict.fromkeys(fields) if not filled(get_field(doc, f))
        ]

    def validate_values(self, doc, types, ranges):
        errors = []
        checks = {
            "str": lambda x: isinstance(x, str),
            "dict": lambda x: isinstance(x, dict),
            "list": lambda x: isinstance(x, list),
            "number": lambda x: type(x) in (int, float)
            and (type(x) is int or math.isfinite(x)),
            "int": lambda x: type(x) is int,
            "bool": lambda x: type(x) is bool,
        }
        for key, kind in types.items():
            v = get_field(doc, key)
            if filled(v) and not checks[kind](v):
                errors.append(f"{key}: очікується {kind}")
        for key, bounds in ranges.items():
            v = get_field(doc, key)
            if filled(v) and (
                not checks["number"](v) or not bounds[0] <= v <= bounds[1]
            ):
                errors.append(f"{key}: очікується діапазон {bounds}")
        for key in ("created_at", "updated_at"):
            v = get_field(doc, key)
            if filled(v):
                try:
                    date.fromisoformat(v)
                except (ValueError, TypeError):
                    errors.append(f"{key}: очікується дата YYYY-MM-DD")
        return errors

    def validate_artifacts(self, doc, repo):
        refs = doc.get("artifact_refs", [])
        if not isinstance(refs, list):
            return ["artifact_refs має бути масивом"]
        errors = []
        for ref in refs:
            try:
                if (
                    not isinstance(ref, str)
                    or not ref.startswith("artifacts/")
                    or not repo.validate_path(ref).is_file()
                ):
                    errors.append(f"Недоступний матеріал: {ref}")
            except (ValueError, OSError):
                errors.append(f"Некоректне посилання: {ref}")
        return errors
