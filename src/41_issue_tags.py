"""Tag every card with every issue from the register that applies to it (a card can carry several).

Writes data/derived/issue_tags.csv: doc_id, issue_ids, evidence_sentence_v1, evidence_negated_v1.
Tagging rules are listed in RULES so each tag can be traced.
"""
import json, re
import pandas as pd

A = pd.read_csv("data/derived/analysis.csv")
D = {json.loads(l)["doc_id"]: json.loads(l)["text"] for l in open("data/raw/documents.jsonl")}
exec(open("src/20_replay_v1_rules.py").read().split("rows = []")[0])  # linked_values()


def v1_evidence(doc_id):
    """The span the v1 card shows: the first matched span by character offset (design doc 3.5)."""
    t = D[doc_id]; cands = []
    for v in linked_values(t):
        if v["value"] < 50:
            cands.append(v["offset"])
    for m in re.finditer(r"heart failure", t, re.I):
        cands.append(m.start())
    for m in re.finditer(r"(diastolic|systolic) dysfunction", t, re.I):
        cands.append(m.start())
    off = min(cands)
    s = max(t.rfind(".", 0, off), t.rfind("\n", 0, off)) + 1
    e = min([x for x in (t.find(".", off), t.find("\n", off)) if x != -1] or [len(t)])
    return t[s:e + 1].strip()


def has(x, v):
    return isinstance(x, str) and x == v


RULES = {
    "P01": lambda r: r.identity_check == "different_patient",
    "P02": lambda r: r.identity_check == "namesake_different_dob",
    "P03": lambda r: r.identity_check == "different_patient" and r.mrn_match is True,
    "P04": lambda r: r.identity_check == "same_patient_mrn_discrepancy",
    "P05": lambda r: has(r.R2_spurious_reason, "form_unchecked"),
    "P06": lambda r: has(r.R1_spurious_reason, "drug_or_contrast_label_threshold") or has(r.R2_spurious_reason, "drug_warning_or_boilerplate"),
    "P07": lambda r: not r.is_echo_report,
    "P10": lambda r: has(r.R1_spurious_reason, "decimal_ef_units_bug"),
    "P11": lambda r: has(r.R1_spurious_reason, "misparsed_number"),
    "P12": lambda r: has(r.R1_spurious_reason, "rvef_linked_as_ef"),
    "P13": lambda r: has(r.R1_spurious_reason, "prior_study_ef"),
    "P14": lambda r: has(r.R2_spurious_reason, "negated") or has(r.R3_spurious_reason, "negated"),
    "P15": lambda r: has(r.R2_spurious_reason, "indication_or_question"),
    "P16": lambda r: has(r.R2_spurious_reason, "family_history") or has(r.R3_spurious_reason, "family_or_other_context"),
    "P17": lambda r: has(r.R3_spurious_reason, "indeterminate") or has(r.R2_spurious_reason, "other"),
    "P18": lambda r: has(r.R3_spurious_reason, "grade_I_diastolic_dysfunction") or has(r.R1_spurious_reason, "range_low_end"),
    "P19": lambda r: str(r.primary_cause).startswith("5") and bool(r.hf_type_stated_in_doc),
    "P20": lambda r: r.evidence_negated_v1,
    "P21": lambda r: r.provider_action == "No action",
}

A["evidence_sentence_v1"] = [v1_evidence(d) for d in A.doc_id]
A["evidence_negated_v1"] = A.evidence_sentence_v1.str.lower().str.contains(r"\b(?:no|not|without|negative)\b", regex=True)
A["issue_ids"] = [", ".join(k for k, f in RULES.items() if f(r)) for r in A.itertuples()]
A[["doc_id", "issue_ids", "evidence_sentence_v1", "evidence_negated_v1"]].to_csv("data/derived/issue_tags.csv", index=False)
for k in RULES:
    sub = A[A.issue_ids.str.contains(rf"\b{k}\b")]
    print(k, len(sub), "accepted", (sub.provider_action == "Accepted").sum())
