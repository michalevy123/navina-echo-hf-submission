"""Every number used in the analysis write-up, computed in one place -> outputs/findings.json."""
import json, collections, pandas as pd

A = pd.read_csv("data/derived/analysis.csv")
F = {}
act = A.provider_action.value_counts()
F["n"] = len(A)
F["actions"] = act.to_dict()
F["acceptance_among_acted"] = round(act["Accepted"] / (act["Accepted"] + act["Rejected"]), 3)
F["cause_by_action"] = pd.crosstab(A.primary_cause, A.provider_action).to_dict(orient="index")
F["cause_by_reason"] = pd.crosstab(A.primary_cause, A.rejection_reason).to_dict(orient="index")
F["no_action_share_by_cause"] = (A.provider_action == "No action").groupby(A.primary_cause).mean().round(3).to_dict()
F["stage_2026"] = A.stage_2026.value_counts().to_dict()
F["stage_by_action"] = pd.crosstab(A.stage_2026, A.provider_action).to_dict(orient="index")

# rule-level precision (does the rule's own trigger reflect a real finding?)
for r in ["R1", "R2", "R3"]:
    fired = A[A[f"{r}_fired"]]
    F[f"{r}_fired"] = len(fired)
    F[f"{r}_valid"] = int(fired[f"{r}_valid"].astype(bool).sum())
    F[f"{r}_spurious_reasons"] = fired[f"{r}_spurious_reason"].value_counts().to_dict()

# classifier
C2 = A[A.primary_cause.str.startswith("2")]
F["not_echo_doc_types"] = C2.doc_type.value_counts().to_dict()
F["not_echo_actions"] = C2.provider_action.value_counts().to_dict()
# all non-echo documents (any cause)
F["all_non_echo"] = int((~A.is_echo_report).sum())

# ingestion
W = A[A.wrong_patient]
F["wrong_patient"] = len(W); F["wrong_patient_actions"] = W.provider_action.value_counts().to_dict()
F["wrong_patient_docs"] = W[["doc_id", "name_in_doc", "name_in_table", "dob_in_doc", "dob_in_table", "provider_action", "stage_2026"]].to_dict(orient="records")
F["identity_check"] = A.identity_check.value_counts().to_dict()
F["identity_by_action"] = pd.crosstab(A.identity_check, A.provider_action).to_dict(orient="index")
F["name_variants"] = A[A.name_variant & ~A.wrong_patient][["doc_id", "name_in_doc", "name_in_table"]].to_dict(orient="records")

# text-not-finding: reasons (a document can carry two)
C3 = A[A.primary_cause.str.startswith("3")]
cnt = collections.Counter(w for s in C3.spurious_trigger_reasons.fillna("") for w in s.split("|") if w)
F["cat3_reasons"] = dict(cnt.most_common())
F["cat3_stage"] = C3.stage_2026.value_counts().to_dict()
C4 = A[A.primary_cause.str.startswith("4")]
F["cat4_reasons"] = C4.spurious_trigger_reasons.value_counts().to_dict()

# justified suggestions: the HF type stated in the document decides the response
J = A[A.primary_cause.str.startswith("5")]
F["justified_by_type_stated"] = pd.crosstab(J.hf_type_stated_in_doc, J.provider_action).to_dict(orient="index")
F["justified_rejection_reasons"] = J.rejection_reason.value_counts().to_dict()
F["justified_lvef_reduced"] = int(J.lvef_reduced.sum())

# counterfactual (offline, assumptions stated in the doc)
acted_j = J[J.provider_action != "No action"]
F["cf_cards_shown_v1"] = len(A); F["cf_cards_shown_suppressed"] = len(J)
F["cf_acceptance_justified_now"] = round((acted_j.provider_action == "Accepted").mean(), 3)
fixed = acted_j[(acted_j.provider_action == "Accepted") | (acted_j.rejection_reason == "More specific diagnosis available")]
F["cf_acceptance_if_specific_code"] = round(len(fixed) / len(acted_j), 3)

json.dump(F, open("outputs/findings.json", "w"), indent=1, default=str)
for k, v in F.items():
    if k not in ("wrong_patient_docs",):
        print(k, ":", v)
