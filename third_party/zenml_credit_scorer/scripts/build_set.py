"""Перенесення документації ZenML Credit Scorer у формат програмного модуля.

Джерело: https://github.com/zenml-io/zenml-projects/tree/793685d49e2cebec308dc264f2dabe223f8affbb/credit-scorer
(ліцензія Apache-2.0). Вихідні файли лежать у ../source без змін.

Правила перенесення
- Змістові поля заповнюються лише відомостями, наявними у вихідних файлах.
  Якщо відомостей немає, поле не створюється.
- Значення, обчислені з вихідних даних (а не записані в них прямо),
  позначено в mapping.md як «обчислено».
- Службові поля: project_id і document_id присвоюються під час реєстрації
  в сховищі модуля; document_type відповідає назві файла;
  author = ZenML GmbH (власник репозиторію, постачальник за Annex IV);
  document_version, created_at, updated_at беруться з тексту документа,
  а за їх відсутності - з історії Git для основного вихідного файла.
- model_version заповнюється лише тоді, коли основний вихідний документ сам
  ідентифікує версію моделі; інакше поле відсутнє.
"""

import html
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "source" / "credit-scorer"
REL = SRC / "docs" / "releases" / "cf52cd4e-5bc2-45e9-b24d-ad5f2902829f"
OUT = ROOT / "project"
PID = "ZEN-CS"
AUTHOR = "ZenML GmbH"
RUN = "cf52cd4e-5bc2-45e9-b24d-ad5f2902829f"


def jload(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def meta(doc_type, doc_id, version, created, updated, model_version, refs):
    d = {
        "document_id": f"{PID}/{doc_id}",
        "project_id": PID,
        "document_type": doc_type,
        "document_version": version,
    }
    if model_version is not None:
        d["model_version"] = model_version
    d.update(
        {
            "created_at": created,
            "updated_at": updated,
            "author": AUTHOR,
            "artifact_refs": [],
            "source_refs": refs,
        }
    )
    return d


def whylogs_summary():
    h = html.unescape((REL / "whylogs_profile.html").read_text(encoding="utf-8"))
    i = h.find('"columns"')
    obj, _ = json.JSONDecoder().raw_decode(h[h.rfind("{", 0, i):])
    return list(obj["columns"]), obj["properties"]


def build():
    if OUT.exists():
        shutil.rmtree(OUT)
    (OUT / "documents").mkdir(parents=True)
    (OUT / "artifacts").mkdir()
    for f in ["whylogs_profile.html", "sbom.json", "eval_visualization.html",
              "evaluation_results.yaml", "approval_record.json"]:
        shutil.copy2(REL / f, OUT / "artifacts" / f)
    shutil.copy2(SRC.parent / "LICENSE", OUT / "artifacts" / "LICENSE_zenml-projects.txt")

    approval = jload(REL / "approval_record.json")
    monitoring = jload(REL / "monitoring_plan.json")
    logcfg = jload(SRC / "docs" / "pipeline_logs" / "log_config.json")
    incidents = jload(SRC / "docs" / "risk" / "incident_log.json")
    sbom = jload(REL / "sbom.json")
    columns, profile_props = whylogs_summary()
    annex = f"releases/{RUN[:8]}/annex_iv.md"

    docs = {}

    # R01 - annex_iv.md, розділи 1(a), 6, 8
    d = meta("system_description", annex + "#1", RUN, "2025-05-22", "2025-05-22",
             "1.3.0", ["annex_iv.md 1(a)", "annex_iv.md 6", "annex_iv.md 8"])
    d.update({
        "system_name": "deployment",
        "intended_purpose": "To evaluate credit risk for loan applicants by providing an objective, fair, and transparent score based on financial history and demographic data.",
        "provider": "ZenML GmbH",
        "description": "EU AI Act Compliant Credit Scoring System for financial institutions",
    })
    docs["system_description"] = d

    # R02 - annex_iv.md, розділи 1(b), 1(d), 1(e), 2(a), 2(c)
    d = meta("architecture", annex + "#1b-2c", RUN, "2025-05-22", "2025-05-22",
             "1.3.0", ["annex_iv.md 1(b)", "annex_iv.md 1(d)", "annex_iv.md 1(e)", "annex_iv.md 2(a)", "annex_iv.md 2(c)"])
    d.update({
        "components": [
            "Stack local-s3: alerter deployer_slack_alerter (slack)",
            "Stack local-s3: orchestrator default (local)",
            "Stack local-s3: data validator whylogs_data_validator (whylogs)",
            "Stack local-s3: artifact store aws-zenml-dev (s3)",
            "Pipeline feature_engineering: ingest, data_profiler, data_splitter, data_preprocessor",
            "Pipeline training: train_model, evaluate_model, risk_assessment",
            "Pipeline deployment: approve_deployment, modal_deployment, generate_annex_iv_documentation",
            "Deployment: Modal + FastAPI (serverless API, auto-scaling), 2 vCPU, 1 GB RAM",
        ],
        "interactions": [
            "ingest -> data_profiler (whylogs profile) and data_splitter -> data_preprocessor -> train_df, test_df",
            "train_model -> credit_scorer, optimal_threshold -> evaluate_model -> evaluation_results -> risk_assessment -> risk_scores",
            "evaluation_results + risk_scores -> approve_deployment -> approval_record -> modal_deployment -> deployment_info",
            "The system processes applicant data through a standardized input format and provides credit risk scores through a REST API; it integrates with ZenML for model versioning and deployment management, and Modal for serverless deployment.",
        ],
    })
    docs["architecture"] = d

    # R03 - risk_scores.yaml (+ risk_register.xlsx, annex_iv.md 5)
    d = meta("risk_register", f"releases/{RUN[:8]}/risk_scores.yaml", RUN, "2025-05-22", "2025-05-23",
             None, ["risk_scores.yaml", "docs/risk/risk_register.xlsx", "annex_iv.md 5"])
    d.update({
        "risks": [
            {"id": "BIAS_PROTECTED_GROUPS", "description": "Unfair bias against protected demographic groups", "severity": "high"},
            {"id": "DRIFT_VULNERABILITY", "description": "ROC-AUC risk proxy > 0.3 indicates drift fragility", "severity": "medium"},
            {"id": "LOW_ACCURACY", "description": "Model accuracy below 0.75", "severity": "medium", "source": "risk_register.xlsx"},
        ],
        "assessment_method": "Standardized scoring matrix evaluates likelihood and impact of each risk (annex_iv.md 5); scores: overall 0.65, risk_auc 0.5, risk_bias 0.8 (risk_scores.yaml).",
        "mitigation_measures": [
            "Re-sample training data; add fairness constraints or post-processing techniques",
            "Enable drift monitoring; schedule periodic retraining",
            "Collect more data; tune hyper-parameters",
        ],
    })
    docs["risk_register"] = d

    # R04 - annex_iv.md 2(d) + README + feature_engineering.yaml + whylogs + model_card
    d = meta("dataset_description", annex + "#2d", RUN, "2025-05-22", "2025-05-22",
             "1.3.0", ["annex_iv.md 2(d)", "README.md", "src/configs/feature_engineering.yaml", "whylogs_profile.html", "model_card.md Limitations"])
    d.update({
        "source": "Historical loan application data (5-year span), annex_iv.md 2(d); Home Credit Default Risk dataset (Kaggle, Home Credit Group), README.md",
        "features": columns,
        "split": {"test_size": 0.35, "method": "data_splitter step (feature_engineering pipeline)"},
        "limitations": "Limited validation on certain demographic groups due to data availability; does not incorporate alternative credit data (utility payments, rent history); may not generalize well to loan types or amounts significantly different from training distribution.",
        "declared_size": "~10,000 records (annex_iv.md 2(d) Dataset Overview); approximately 20,000 records (annex_iv.md 2(d) Data Processing Methodology)",
    })
    d["artifact_refs"] = ["artifacts/whylogs_profile.html"]
    docs["dataset_description"] = d

    # R05 - whylogs_profile.html + feature_engineering.yaml
    d = meta("data_quality_report", f"releases/{RUN[:8]}/whylogs_profile.html", "f8d2c2d", "2025-05-23", "2025-05-23",
             None, ["whylogs_profile.html", "src/configs/feature_engineering.yaml"])
    d.update({
        "missing_values": profile_props["missing_cells"],
        "checks": [
            "whylogs data profiling (data_quality_profile: True)",
            "data schema validation (data_schema_validation: True)",
            "minimum feature coverage 0.95",
        ],
        "observations": profile_props["observations"],
        "missing_percentage": round(profile_props["missing_percentage"], 2),
    })
    d["artifact_refs"] = ["artifacts/whylogs_profile.html"]
    docs["data_quality_report"] = d

    # R06 - training.yaml + model_card.md + sbom.json
    comps = {c["name"]: c["version"] for c in sbom.get("components", []) if c.get("name") in
             ("lightgbm", "scikit-learn", "pandas", "numpy", "zenml", "fairlearn")}
    d = meta("training_report", "src/configs/training.yaml", "f8d2c2d", "2025-05-20", "2025-05-23",
             None, ["src/configs/training.yaml", "model_card.md Model Details", "sbom.json"])
    d.update({
        "algorithm": "LGBMClassifier (LightGBM)",
        "hyperparameters": {"objective": "binary", "eval_metric": "auc", "learning_rate": 0.05,
                            "num_leaves": 20, "max_depth": 5, "n_estimators": 250,
                            "min_child_samples": 30, "subsample": 0.8, "colsample_bytree": 0.8,
                            "reg_alpha": 0.1, "reg_lambda": 0.1},
        "environment": {"resources": "cpu_count 2, memory 1GB", **comps},
        "random_seed": 42,
    })
    d["artifact_refs"] = ["artifacts/sbom.json"]
    docs["training_report"] = d

    # R07 - evaluation_results.yaml + deployment.yaml (approve_deployment)
    d = meta("testing_report", f"releases/{RUN[:8]}/evaluation_results.yaml", "f8d2c2d", "2025-05-23", "2025-05-23",
             None, ["evaluation_results.yaml", "src/configs/feature_engineering.yaml", "src/configs/deployment.yaml"])
    d.update({
        "test_dataset": {"sample_count": 5647 + 801 + 320 + 232},
        "testing_method": "Hold-out test set (test_size 0.35), threshold sweep with cost matrix fn_cost 10, fp_cost 1; optimal threshold 0.63",
        "metrics": ["accuracy", "auc_roc", "precision", "recall", "f1_score", "balanced_accuracy", "normalized_cost", "disparate_impact_ratio"],
        "acceptance_criteria": {"accuracy": 0.70, "disparate_impact_threshold": 0.80, "risk_score": 0.60},
        "results": {"accuracy": 0.8398571428571429, "precision": 0.2245885769603098,
                    "recall": 0.42028985507246375, "f1_score": 0.29274447949526816,
                    "roc_auc": 0.749974995055202, "min_disparate_impact_ratio": 0.161411728242175},
    })
    d["artifact_refs"] = ["artifacts/evaluation_results.yaml", "artifacts/eval_visualization.html"]
    docs["testing_report"] = d

    # R08 - model_card.md
    d = meta("model_card", f"releases/{RUN[:8]}/model_card.md", "2025-05-22", "2025-05-22", "2025-05-22",
             "2025-05-22", ["model_card.md"])
    d.update({
        "model_id": "bff4d94d",
        "intended_use": "This model is designed to assist financial institutions in assessing credit risk for loan applicants. It predicts the probability of loan default based on applicant financial and demographic data. The primary use case is to support human decision-makers in loan approval processes.",
        "limitations": "Model performance may degrade when faced with economic conditions significantly different from the training period; limited validation on certain demographic groups due to data availability; does not incorporate alternative credit data (utility payments, rent history); may not generalize well to loan types or amounts significantly different from training distribution.",
        "interpretation": "Model outputs a probability score (0-1). Recommended thresholds: low risk 0.0-0.3, medium risk 0.3-0.6, high risk 0.6-1.0.",
    })
    docs["model_card"] = d

    # R09 - approval_record.json + annex_iv.md 2(e) + qms/roles_and_responsibilities.md
    d = meta("human_oversight", f"releases/{RUN[:8]}/approval_record.json", approval["approval_id"],
             approval["timestamp"][:10], approval["timestamp"][:10], approval["model_id"],
             ["approval_record.json", "annex_iv.md 2(e)", "docs/templates/qms/roles_and_responsibilities.md"])
    d.update({
        "responsible_roles": ["AI Compliance Officer (named individual: TBD)", "ML Engineering Lead (TBD)",
                              "Data Governance Manager (TBD)", "Quality Assurance Lead (TBD)",
                              "Incident Response Manager (TBD)"],
        "control_procedure": "Human oversight is implemented through a mandatory approval workflow before any deployment (annex_iv.md 2(e)); approval thresholds: accuracy 0.7, disparate impact 0.8, risk score 0.6.",
        "intervention": f"{approval['rationale']}; approved={approval['approved']}, criteria_met={approval['criteria_met']}, failed_criteria={approval['failed_criteria']}, approver={approval['approver']}",
    })
    d["artifact_refs"] = ["artifacts/approval_record.json"]
    docs["human_oversight"] = d

    # R10 - log_config.json + incident_log.json
    d = meta("logging_policy", "docs/pipeline_logs/log_config.json", "396126c", "2025-05-20", "2025-05-20",
             None, ["docs/pipeline_logs/log_config.json", "docs/risk/incident_log.json", "log_metadata.json"])
    d.update({
        "event_types": [f"root logger level {logcfg['root']['level']}"] +
                       sorted({i["description"] for i in incidents}),
        "retention_policy": f"{logcfg['retention']['days']} days, policy {logcfg['retention']['policy']}: {logcfg['retention']['description']}",
        "storage_method": f"{logcfg['handlers']['file']['class']} -> {logcfg['handlers']['file']['filename']} (maxBytes {logcfg['handlers']['file']['maxBytes']}, backupCount {logcfg['handlers']['file']['backupCount']}); backup_location {logcfg['retention']['backup_location']}",
    })
    docs["logging_policy"] = d

    # R11 - robustness_report: відповідного документа у вихідних матеріалах немає

    # R12 - annex_iv.md 2(h)
    d = meta("cybersecurity", annex + "#2h", RUN, "2025-05-22", "2025-05-22",
             "1.3.0", ["annex_iv.md 2(h)"])
    d.update({
        "threats": ["model extraction", "adversarial attacks"],
        "controls": ["End-to-end encryption for all data in transit and at rest",
                     "Access controls with role-based permissions for model interaction",
                     "Audit logging of all system access and predictions",
                     "Regular vulnerability assessments of the deployment infrastructure",
                     "Secure CI/CD pipeline with automated security scanning",
                     "Protection against model extraction or adversarial attacks"],
    })
    docs["cybersecurity"] = d

    # R13 - annex_iv.md 6
    d = meta("change_history", annex + "#6", RUN, "2025-05-22", "2025-05-22",
             "1.3.0", ["annex_iv.md 6"])
    d.update({"changes": [
        {"version": "1.0.0", "date": "2025-03-01", "description": "Initial production model with baseline fairness constraints"},
        {"version": "1.1.0", "date": "2025-03-15", "description": "Enhanced preprocessing pipeline for improved missing value handling"},
        {"version": "1.2.0", "date": "2025-04-10", "description": "Implemented post-processing fairness adjustments based on initial performance data"},
        {"version": "1.2.1", "date": "2025-04-25", "description": "Optimized feature engineering process for protected attributes"},
        {"version": "1.3.0", "date": "2025-05-18", "description": "Comprehensive update with improved bias mitigation and EU AI Act compliance documentation"},
    ]})
    docs["change_history"] = d

    # R14 - monitoring_plan.json
    d = meta("monitoring_plan", f"releases/{RUN[:8]}/monitoring_plan.json", monitoring["plan_id"],
             monitoring["created_at"][:10], monitoring["created_at"][:10], monitoring["model_id"],
             ["monitoring_plan.json"])
    d.update({
        "indicators": [
            f"accuracy_drop: {monitoring['alert_thresholds']['accuracy_drop']}",
            f"data_drift_score: {monitoring['alert_thresholds']['data_drift_score']}",
            "fairness_metrics: disparate_impact_min {disparate_impact_min}, disparate_impact_max {disparate_impact_max}".format(
                **monitoring["alert_thresholds"]["fairness_metrics"]),
        ],
        "frequency": "; ".join(f"{k}: {v}" for k, v in monitoring["monitoring_frequency"].items()),
        "response_procedure": "; ".join(f"{k}: {v}" for k, v in monitoring["response_procedures"].items()),
        "responsible_parties": monitoring["responsible_parties"],
    })
    docs["monitoring_plan"] = d

    for name, d in docs.items():
        (OUT / "documents" / f"{name}.json").write_text(
            json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    profile = {
        "project_id": PID,
        "system_name": "ZenML Credit Scorer (сторонній проєкт, run cf52cd4e)",
        "intended_purpose": docs["system_description"]["intended_purpose"],
        "application_domain": "credit_scoring",
        "operator_role": "provider",
        "risk_level": "high",
        "ml_task": "binary_classification",
        "training_data_used": True,
        "lifecycle_stage": "deployment",
        "model_version": "1.3.0",
        "article_50_applicable": False,
    }
    (OUT / "project.json").write_text(json.dumps(profile, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("documents:", len(docs))


if __name__ == "__main__":
    sys.exit(build())
