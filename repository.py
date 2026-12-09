import json, hashlib
from pathlib import Path
from dataclasses import asdict
from models import ProjectProfile, ControlRule

BASE = Path(__file__).resolve().parent


def read_json(path):
    def unique(pairs):
        obj = {}
        for k, v in pairs:
            if k in obj:
                raise ValueError(f"Повтор ключа: {k}")
            obj[k] = v
        return obj

    def bad(x):
        raise ValueError(f"Недопустиме число: {x}")

    return json.loads(
        Path(path).read_text(encoding="utf-8-sig"),
        object_pairs_hook=unique,
        parse_constant=bad,
    )


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    tmp.replace(path)


class ProjectRepository:
    def __init__(self, root, rules_path=None):
        self.root = Path(root).resolve()
        self.rules_path = Path(
            rules_path or BASE / "rules" / "ai_act_rules.json"
        )
        self.rule_metadata = {}

    def validate_path(self, rel):
        if (
            not isinstance(rel, str)
            or not rel
            or Path(rel).is_absolute()
            or "\\" in rel
            or ":" in rel
        ):
            raise ValueError("Потрібен безпечний відносний шлях.")
        p = (self.root / rel).resolve()
        if not p.is_relative_to(self.root):
            raise ValueError("Шлях виходить за межі проєкту.")
        return p

    def load_profile(self):
        return ProjectProfile.from_dict(
            read_json(self.validate_path("project.json"))
        )

    def save_profile(self, profile):
        write_json(self.validate_path("project.json"), asdict(profile))

    def load_rules(self):
        raw = read_json(self.rules_path)
        if (
            not isinstance(raw, dict)
            or not isinstance(raw.get("rules"), list)
            or not raw["rules"]
            or not isinstance(raw.get("version"), str)
        ):
            raise ValueError("Некоректна структура набору правил.")
        ids = set()
        out = []
        for item in raw["rules"]:
            if not isinstance(item, dict):
                raise ValueError("Некоректне правило.")
            r = ControlRule(**item)
            if not isinstance(r.id, str) or not r.id or r.id in ids:
                raise ValueError("Неунікальний або порожній ID правила.")
            if r.check_type not in {
                "required_fields",
                "exists",
                "consistency",
                "manual",
            }:
                raise ValueError(f"Невідомий тип правила {r.id}.")
            if (
                not isinstance(r.legal_basis, dict)
                or not r.legal_basis.get("article")
                or not isinstance(r.conditions, dict)
                or not isinstance(r.required_fields, list)
                or not all(isinstance(f, str) and f for f in r.required_fields)
            ):
                raise ValueError(f"Некоректна конфігурація {r.id}.")
            if any(
                k not in ProjectProfile.__dataclass_fields__
                for k in r.conditions
            ):
                raise ValueError(f"Невідоме поле умови {r.id}.")
            if not isinstance(r.field_types, dict) or any(
                t not in {"str", "dict", "list", "number", "int", "bool"}
                for t in r.field_types.values()
            ):
                raise ValueError(f"Невідомий тип поля {r.id}.")
            if not isinstance(r.ranges, dict) or any(
                not isinstance(b, list)
                or len(b) != 2
                or any(type(x) not in (int, float) for x in b)
                or b[0] > b[1]
                for b in r.ranges.values()
            ):
                raise ValueError(f"Некоректний діапазон {r.id}.")
            if r.check_type in {"required_fields", "exists"}:
                self.validate_path("documents/" + r.document)
            ids.add(r.id)
            out.append(r)
        self.rule_metadata = {
            "version": raw["version"],
            "legal_reference": raw.get("legal_reference", ""),
            "sha256": hashlib.sha256(self.rules_path.read_bytes()).hexdigest(),
        }
        return out

    def load_document(self, name):
        return read_json(self.validate_path("documents/" + name))

    def document_exists(self, name):
        return self.validate_path("documents/" + name).is_file()
