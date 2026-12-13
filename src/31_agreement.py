"""Field-level agreement between two extraction runs on the documents both processed.

usage: python3 src/31_agreement.py data/derived/analysis.csv data/derived/analysis_gemini_validation.csv
Raw fields are compared as extracted; derived fields after the same code has run on each.
"""
import sys, pandas as pd
from sklearn.metrics import cohen_kappa_score

a = pd.read_csv(sys.argv[1]).set_index("doc_id")
b = pd.read_csv(sys.argv[2]).set_index("doc_id")
ids = sorted(set(a.index) & set(b.index))
a, b = a.loc[ids], b.loc[ids]
rows = []
for col in ["is_echo_report", "doc_type", "wrong_patient", "diastolic_grade", "filling_pressure_elevated", "lvef_reduced",
            "hf_documented_in_doc", "reader_conclusion", "hf_type_stated_in_doc", "stage_2026", "primary_cause"]:
    x, y = a[col].astype(object).where(a[col].notna(), "null").astype(str), b[col].astype(object).where(b[col].notna(), "null").astype(str)
    agree = (x == y).mean()
    try:
        k = cohen_kappa_score(x, y)
    except Exception:
        k = float("nan")
    rows.append({"field": col, "n": len(ids), "agreement": round(agree, 3), "kappa": round(k, 2)})
lv = pd.concat([a.lvef_current_pct, b.lvef_current_pct], axis=1, keys=["a", "b"])
both_null = lv.isna().all(axis=1); both = lv.notna().all(axis=1)
within5 = ((lv.a - lv.b).abs() <= 5) & both
rows.append({"field": "lvef_current_pct (±5 points or both absent)", "n": len(ids),
             "agreement": round((within5 | both_null).mean(), 3), "kappa": None})
R = pd.DataFrame(rows)
print(R.to_string(index=False))
dis = a.primary_cause != b.primary_cause
print("\nprimary_cause disagreements:")
print(pd.DataFrame({"run_a": a.primary_cause[dis], "run_b": b.primary_cause[dis]}).to_string())
R.to_csv(sys.argv[2].replace(".csv", "_agreement.csv"), index=False)
