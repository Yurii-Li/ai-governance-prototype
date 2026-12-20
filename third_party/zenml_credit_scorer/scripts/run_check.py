"""Запуск програмного модуля AI Governance Prototype (v1.0.1, коміт e1bbed6) на комплекті ZenML
та порівняння з ручною перевіркою."""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PROTO = next(p for p in ROOT.parents if (p / "controller.py").is_file())
sys.path.insert(0, str(PROTO))
from controller import ApplicationController

c = ApplicationController()
c.load_project(ROOT / "project")
rep = c.run_check()
manual = json.loads((ROOT / "manual_review.json").read_text(encoding="utf-8"))["rules"]
FAIL = {"MISSING", "INCOMPLETE", "INVALID", "MISMATCH"}
rows, tp = [], dict(TP=0, FP=0, FN=0, TN=0)
for r in rep["results"]:
    rid, st = r["rule_id"], r["status"]
    m = manual[rid]["deficiency"]
    a = st in FAIL
    k = ("TP" if m else "FP") if a else ("FN" if m else "TN")
    tp[k] += 1
    rows.append({"rule": rid, "status": st, "missing_fields": r.get("missing_fields", []),
                 "details": r.get("details", ""), "manual_deficiency": m, "outcome": k})
n = sum(tp.values())
acc = (tp["TP"] + tp["TN"]) / n
prec = tp["TP"] / (tp["TP"] + tp["FP"]) if tp["TP"] + tp["FP"] else 0
rec = tp["TP"] / (tp["TP"] + tp["FN"]) if tp["TP"] + tp["FN"] else 0
f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0
spec = tp["TN"] / (tp["TN"] + tp["FP"]) if tp["TN"] + tp["FP"] else 0
out = {"report_id": rep["report_id"], "summary": rep["summary"], "confusion": tp,
       "metrics": {"accuracy": acc, "precision": prec, "recall": rec, "f1": f1, "specificity": spec},
       "rows": rows}
(ROOT / "comparison.json").write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
for x in rows:
    print(x["rule"], x["status"], x["outcome"], "|", x["details"][:150])
print(rep["summary"]); print(tp); print({k: round(v * 100, 2) for k, v in out["metrics"].items()})
