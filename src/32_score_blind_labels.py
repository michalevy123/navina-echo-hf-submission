"""Score the LLM-based analysis against Michal's blind clinical labels (30 documents).

Michal's own extra values ("Uncertain", "Technically Limited Study") are reported apart, not as disagreements.
A range LVEF (45-55) is scored by its midpoint. Writes outputs/blind_label_agreement.csv and a per-document diff.
"""
import ast
import pandas as pd

L = pd.read_csv("data/derived/blind_labels_michal.csv", dtype=str).fillna("")
A = pd.read_csv("data/derived/analysis.csv").set_index("doc_id")
causes = A.primary_cause.str[0]


def lvef(v):
    if not v: return None
    if "-" in v:
        lo, hi = v.split("-"); return (float(lo) + float(hi)) / 2
    return float(v)


def listy(v):
    if not isinstance(v, str) or v in ("", "[]"): return False
    try: return len(ast.literal_eval(v)) > 0
    except Exception: return True


STAGE = {"C: HF": "stage_C", "B only: pre-HF": "stage_B_only", "No abnormality": "no_cardiac_abnormality",
         "Not assessable": "not_echo_no_hf_evidence"}
DD = {"Normal": "normal", "I": "I", "II": "II", "III": "III", "Indeterminate": "indeterminate", "Not reported": "not_reported"}

rows = []
for r in L.itertuples():
    a = A.loc[r.doc_id]
    model_decision = ("Accept" if a.primary_cause.startswith("5") and not a.hf_type_stated_in_doc
                      else "Reject: more specific dx" if a.primary_cause.startswith("5") else "Reject")
    m_dec = "Reject" if r.decision in ("Reject: incorrect", "Reject: insufficient info") else r.decision
    lv_m, lv_a = lvef(r.lvef), (None if pd.isna(a.lvef_current_pct) else float(a.lvef_current_pct))
    checks = {
        "echo report": (r.echo == "Yes", bool(a.is_echo_report)),
        "same patient": (r.same_patient == "Yes", not bool(a.wrong_patient)),
        "LVEF (±5)": ("ok" if (lv_m is None and lv_a is None) or (lv_m is not None and lv_a is not None and abs(lv_m - lv_a) <= 5) else (lv_m, lv_a), "ok"),
        "diastolic grade": (DD.get(r.dd_grade, r.dd_grade), str(a.diastolic_grade)),
        "HF named in doc": (r.hf_named, "Yes" if a.hf_documented_in_doc else "No"),
        "HF type named": (r.hf_type_named == "Yes", bool(a.hf_type_stated_in_doc)),
        "symptoms/signs/therapy": (r.symptoms == "Yes", listy(a.symptoms_signs) or listy(a.hf_therapy)),
        "stage": (STAGE.get(r.stage, r.stage), a.stage_2026),
        "card decision": (m_dec, model_decision),
    }
    for f, (m, llm) in checks.items():
        special = m in ("Uncertain", "Technically Limited Study")
        rows.append(dict(doc_id=r.doc_id, cause=causes[r.doc_id], field=f, michal=m, analysis=llm,
                         status="michal_uncertain" if special else ("agree" if m == llm else "disagree")))

D = pd.DataFrame(rows)
D.to_csv("data/derived/blind_label_comparison.csv", index=False)
S = (D[D.status != "michal_uncertain"].groupby("field").status.value_counts().unstack(fill_value=0))
S["n"] = S.sum(axis=1); S["agreement"] = (S.get("agree", 0) / S.n).round(3)
S["michal_uncertain"] = D[D.status == "michal_uncertain"].groupby("field").size().reindex(S.index).fillna(0).astype(int)
S.to_csv("outputs/blind_label_agreement.csv")
print(S.to_string())
print("\nby cause (all fields):")
print(D[D.status != "michal_uncertain"].groupby("cause").status.value_counts().unstack(fill_value=0).to_string())
print("\ndisagreements:")
print(D[D.status == "disagree"][["doc_id", "cause", "field", "michal", "analysis"]].to_string(index=False))
print("\nMichal uncertain:")
print(D[D.status == "michal_uncertain"][["doc_id", "cause", "field", "michal", "analysis"]].to_string(index=False))
