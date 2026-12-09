"""Reproduce synthetic binary classification and create demonstration document sets."""

import sys, shutil, csv, platform
from pathlib import Path
from datetime import date

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import numpy as np
import sklearn
from sklearn.model_selection import train_test_split
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import make_pipeline
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    roc_auc_score,
    confusion_matrix,
)
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter
from repository import BASE, write_json, read_json

SEED = 42
FEATURE_LABELS_UA = [
    "Річний дохід",
    "Боргове навантаження",
    "Прострочені платежі",
    "Кредитна історія, міс.",
    "Заощадження",
]


def metrics(model, x, y):
    pred = model.predict(x)
    prob = model.predict_proba(x)[:, 1]
    return {
        k: float(v)
        for k, v in {
            "accuracy": accuracy_score(y, pred),
            "precision": precision_score(y, pred, zero_division=0),
            "recall": recall_score(y, pred, zero_division=0),
            "f1_score": f1_score(y, pred, zero_division=0),
            "roc_auc": roc_auc_score(y, prob),
        }.items()
    }


def generate(destination):
    dest = Path(destination)
    complete = dest / "demo_complete"
    docs = complete / "documents"
    art = complete / "artifacts"
    docs.mkdir(parents=True, exist_ok=True)
    art.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)
    n = 2500
    income = rng.lognormal(10.6, 0.55, n)
    debt = rng.beta(2, 5, n)
    late = rng.poisson(0.65, n)
    history = rng.integers(1, 241, n)
    savings = rng.lognormal(8.4, 1, n)
    x = np.column_stack([income, debt, late, history, savings])
    features = [
        "annual_income",
        "debt_ratio",
        "late_payments",
        "credit_history_months",
        "savings",
    ]
    logits = (
        -1.3
        + 3.6 * (debt - 0.25)
        + 0.85 * late
        - 0.007 * (history - 80)
        - 0.000018 * (income - 40000)
        - 0.000035 * (savings - 5000)
    )
    y = rng.binomial(1, 1 / (1 + np.exp(-logits)))
    train, test = train_test_split(
        np.arange(n), test_size=0.25, random_state=SEED, stratify=y
    )
    model = make_pipeline(
        StandardScaler(), LogisticRegression(random_state=SEED, max_iter=1000)
    )
    model.fit(x[train], y[train])
    results = metrics(model, x[test], y[test])
    stressed = x[test].copy()
    stressed[:, 0] *= 0.8
    stressed[:, 1] = np.minimum(stressed[:, 1] + 0.1, 1)
    stress = metrics(model, stressed, y[test])
    cm = confusion_matrix(y[test], model.predict(x[test])).tolist()
    with (art / "synthetic_dataset.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(["row_id", *features, "target", "split"])
        testset = set(test.tolist())
        w.writerows(
            [
                [i, *x[i], int(y[i]), "test" if i in testset else "train"]
                for i in range(n)
            ]
        )
    with (art / "test_predictions.csv").open(
        "w", newline="", encoding="utf-8"
    ) as f:
        w = csv.writer(f)
        w.writerow(["row_id", "actual", "predicted", "probability"])
        w.writerows(
            zip(
                test,
                y[test],
                model.predict(x[test]),
                model.predict_proba(x[test])[:, 1],
            )
        )
    plt.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "DejaVu Serif"],
            "font.size": 12,
        }
    )
    comma = FuncFormatter(
        lambda v, _: f"{v:g}".replace(".", ",").replace("-", "−")
    )
    fig, ax = plt.subplots(figsize=(5, 4))
    im = ax.imshow(cm, cmap="Blues")
    ax.set_xticks([0, 1], ["0", "1"])
    ax.set_yticks([0, 1], ["0", "1"])
    ax.set(xlabel="Прогнозований клас", ylabel="Фактичний клас")
    for i in range(2):
        for j in range(2):
            ax.text(
                j,
                i,
                cm[i][j],
                ha="center",
                va="center",
                color=(
                    "white"
                    if cm[i][j] > max(max(r) for r in cm) / 2
                    else "black"
                ),
            )
    fig.tight_layout()
    fig.savefig(art / "confusion_matrix.png", dpi=160)
    plt.close(fig)
    fig, ax = plt.subplots(figsize=(7, 4))
    vals = model.named_steps["logisticregression"].coef_[0]
    ax.barh(FEATURE_LABELS_UA, vals)
    ax.axvline(0, color="black", lw=0.8)
    ax.set_xlabel("Значення стандартизованого коефіцієнта")
    ax.xaxis.set_major_formatter(comma)
    fig.tight_layout()
    fig.savefig(art / "model_coefficients.png", dpi=160)
    plt.close(fig)
    profile = {
        "project_id": "ML-001",
        "system_name": "Credit Risk Classifier — навчальний приклад",
        "intended_purpose": "Умовне оцінювання кредитоспроможності фізичних осіб; синтетичні дані, не для реальних рішень.",
        "application_domain": "credit_scoring",
        "operator_role": "provider",
        "risk_level": "high",
        "ml_task": "binary_classification",
        "training_data_used": True,
        "lifecycle_stage": "testing",
        "model_version": "1.0.0",
        "article_50_applicable": False,
    }
    write_json(complete / "project.json", profile)
    today = date.today().isoformat()
    env = {
        "python": platform.python_version(),
        "numpy": np.__version__,
        "scikit_learn": sklearn.__version__,
    }

    def doc(i, name, refs=(), **fields):
        write_json(
            docs / (name + ".json"),
            dict(
                document_id=f"DOC-{i:03}",
                project_id="ML-001",
                document_type=name,
                document_version="1.0",
                model_version="1.0.0",
                created_at=today,
                updated_at=today,
                author="Демонстраційний генератор (синтетичні дані)",
                artifact_refs=list(refs),
                **fields,
            ),
        )

    doc(
        1,
        "system_description",
        system_name=profile["system_name"],
        intended_purpose=profile["intended_purpose"],
        provider="Умовний постачальник (навчальний приклад)",
    )
    doc(
        2,
        "architecture",
        components=[
            "Генератор синтетичних даних",
            "StandardScaler",
            "LogisticRegression",
        ],
        interactions=["Вибірка → масштабування → класифікатор → прогноз"],
    )
    doc(
        3,
        "risk_register",
        risks=[
            {
                "id": "RK1",
                "description": "Помилкова класифікація",
                "assessment": "Умовний ризик, без реальних наслідків у навчальному прикладі",
            }
        ],
        assessment_method="Якісний аналіз сценаріїв (приклад, не юридичний висновок)",
        mitigation_measures=[
            "Не використовувати для реальних кредитних рішень",
            "Перевіряти помилки та обмеження",
        ],
    )
    doc(
        4,
        "dataset_description",
        ["artifacts/synthetic_dataset.csv"],
        source="Синтетична генерація NumPy; seed=42; не персональні дані",
        dataset_version="1.0",
        features=features,
        split={"train": len(train), "test": len(test)},
        limitations="Не репрезентує реальних позичальників або кредитну поведінку.",
    )
    doc(
        5,
        "data_quality_report",
        missing_values=int(np.isnan(x).sum()),
        duplicate_rows=int(n - len(np.unique(x, axis=0))),
        checks=["Перевірка NaN", "Перевірка дублікатів"],
        findings="Формальні перевірки синтетичної вибірки; репрезентативність реального населення не встановлювалася.",
    )
    doc(
        6,
        "training_report",
        algorithm="LogisticRegression зі StandardScaler",
        hyperparameters={"max_iter": 1000, "random_state": SEED, "C": 1.0},
        environment=env,
        random_seed=SEED,
    )
    doc(
        7,
        "testing_report",
        ["artifacts/test_predictions.csv", "artifacts/confusion_matrix.png"],
        test_dataset={
            "dataset_id": "SYNTH-CREDIT",
            "dataset_version": "1.0",
            "sample_count": len(test),
        },
        testing_method="Стратифіковане розбиття 75/25, навчання лише на train",
        metrics=list(results),
        acceptance_criteria={
            "roc_auc_min": 0.65,
            "note": "Умовний навчальний критерій, не юридична вимога",
        },
        results=results,
        confusion_matrix=cm,
    )
    doc(
        8,
        "model_card",
        ["artifacts/model_coefficients.png"],
        intended_use="Навчальна демонстрація бінарної класифікації",
        limitations="Синтетичні дані; не призначено для реального скорингу; причинність не встановлюється.",
        interpretation="Коефіцієнти логістичної регресії для стандартизованих ознак; позитивний коефіцієнт збільшує логарифм відношення шансів за фіксованих інших ознак.",
    )
    doc(
        9,
        "human_oversight",
        responsible_roles=["Умовний фахівець з перевірки"],
        control_procedure="Передбачено ручний перегляд результату; реального процесу кредитування немає.",
        intervention="Не використовувати прогноз у реальному рішенні; припинити демонстрацію за помилки.",
    )
    doc(
        10,
        "logging_policy",
        event_types=["Запуск експерименту", "Версія даних", "Метрики"],
        retention_policy="Навчальний план: зберігати матеріали експерименту; строк реального зберігання не встановлено.",
        storage_method="Локальні файли експерименту; виробниче журналювання не реалізовано.",
    )
    doc(
        11,
        "robustness_report",
        scenarios=[
            "Зменшення доходу на 20% та збільшення боргового співвідношення на 0,1 у тестовій вибірці"
        ],
        criteria={
            "note": "Порівняння метрик з базовим тестом; без висновку про юридичну відповідність"
        },
        results={
            "baseline": results,
            "perturbed": stress,
            "accuracy_delta": stress["accuracy"] - results["accuracy"],
        },
    )
    doc(
        12,
        "cybersecurity",
        threats=["Підміна документації", "Несанкціонований доступ"],
        controls=["Локальна робота", "Перевірка шляхів у модулі контролю"],
        limitations="Навчальний опис; аудит кібербезпеки ML-системи не виконано.",
    )
    doc(
        13,
        "change_history",
        changes=[
            {
                "version": "1.0.0",
                "date": today,
                "description": "Початкове навчання моделі на синтетичних даних",
            }
        ],
    )
    doc(
        14,
        "monitoring_plan",
        indicators=[
            "Розподіл ознак",
            "Розподіл прогнозів",
            "Метрики за наявності фактичних міток",
        ],
        frequency="Умовно щомісяця після розгортання",
        response_procedure="Перевірити причини відхилень; не розгортати демонстраційну модель.",
    )

    def clone(name):
        target = dest / name
        if target.exists():
            shutil.rmtree(target)
        shutil.copytree(
            complete, target, ignore=shutil.ignore_patterns("reports")
        )
        return target

    def edit(p, key, value):
        d = read_json(p)
        d[key] = value
        write_json(p, d)

    miss = clone("demo_missing")
    (miss / "documents/human_oversight.json").unlink()
    edit(miss / "documents/testing_report.json", "acceptance_criteria", {})
    edit(miss / "documents/dataset_description.json", "source", "")
    inv = clone("demo_invalid")
    (inv / "documents/risk_register.json").write_text(
        '{"broken":', encoding="utf-8"
    )
    edit(inv / "documents/model_card.json", "model_version", "0.9.0")
    edit(inv / "documents/data_quality_report.json", "missing_values", -1)
    unknown = clone("demo_unknown")
    edit(unknown / "project.json", "risk_level", "unknown")
    other = clone("demo_other")
    edit(other / "project.json", "risk_level", "other")
    expected = {
        "demo_complete": {},
        "demo_missing": {
            "R04": "INCOMPLETE",
            "R07": "INCOMPLETE",
            "R09": "MISSING",
            "R15": "INCOMPLETE",
        },
        "demo_invalid": {
            "R03": "INVALID",
            "R05": "INVALID",
            "R08": "MISMATCH",
            "R15": "MISMATCH",
        },
        "demo_unknown": {f"R{i:02}": "UNKNOWN" for i in range(1, 16)},
        "demo_other": {f"R{i:02}": "NOT_APPLICABLE" for i in range(1, 16)},
    }
    write_json(
        dest / "expected_statuses.json",
        {
            k: {f"R{i:02}": v.get(f"R{i:02}", "PASSED") for i in range(1, 16)}
            for k, v in expected.items()
        },
    )
    write_json(
        dest / "experiment_summary.json",
        {
            "synthetic": True,
            "seed": SEED,
            "n": n,
            "train": len(train),
            "test": len(test),
            "positive_count": int(y.sum()),
            "metrics": results,
            "stress_metrics": stress,
            "confusion_matrix": cm,
            "environment": env,
        },
    )
    print(results)


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument(
        "--output", type=Path, default=BASE / "regenerated_projects"
    )
    args = p.parse_args()
    generate(args.output)
