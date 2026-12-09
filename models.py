from dataclasses import dataclass, field
from typing import Any

STATUSES = {
    "PASSED": "Пройдено",
    "MISSING": "Документ відсутній",
    "INCOMPLETE": "Документ неповний",
    "INVALID": "Помилка структури",
    "MISMATCH": "Розбіжність",
    "NOT_APPLICABLE": "Не застосовується",
    "UNKNOWN": "Потрібне уточнення",
    "MANUAL_REVIEW": "Експертна перевірка",
}
AUTOMATED = {"PASSED", "MISSING", "INCOMPLETE", "INVALID", "MISMATCH"}


@dataclass
class ProjectProfile:
    project_id: str
    system_name: str
    intended_purpose: str = ""
    application_domain: str = ""
    operator_role: str = "unknown"
    risk_level: str = "unknown"
    ml_task: str = ""
    training_data_used: bool | None = None
    lifecycle_stage: str = ""
    model_version: str = ""
    article_50_applicable: bool | None = None

    @classmethod
    def from_dict(cls, data):
        if not isinstance(data, dict):
            raise ValueError("Профіль має бути JSON-об’єктом.")
        for key in ("project_id", "system_name"):
            if not isinstance(data.get(key), str) or not data[key].strip():
                raise ValueError(f"Профіль: обов’язкове поле {key}.")
        for key in cls.__dataclass_fields__:
            if key not in data:
                continue
            val = data[key]
            if key in ("training_data_used", "article_50_applicable"):
                if val is not None and type(val) is not bool:
                    raise ValueError(f"Некоректний тип {key}.")
            elif not isinstance(val, str):
                raise ValueError(f"Некоректний тип {key}.")
        for key, allowed in [
            ("operator_role", {"provider", "deployer", "unknown"}),
            ("risk_level", {"high", "other", "prohibited", "unknown"}),
        ]:
            if data.get(key, "unknown") not in allowed:
                raise ValueError(f"Недопустиме значення {key}.")
        return cls(
            **{k: v for k, v in data.items() if k in cls.__dataclass_fields__}
        )


@dataclass
class ControlRule:
    id: str
    title: str
    legal_basis: dict
    conditions: dict
    document: str
    check_type: str
    required_fields: list
    recommendation: str
    field_types: dict = field(default_factory=dict)
    ranges: dict = field(default_factory=dict)


@dataclass
class CheckResult:
    rule_id: str
    title: str
    legal_basis: dict
    status: str
    document: str
    missing_fields: list = field(default_factory=list)
    details: str = ""
    recommendation: str = ""
