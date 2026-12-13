"""Merge the recommendations table, the v1 rule replay and the LLM extraction into one row per document,
and apply every decision in code (the LLM only supplies facts).

Outputs: data/derived/analysis.csv (all fields) and outputs/extracted_table.csv (the deliverable columns).
Provisional clinical thresholds (Michal to confirm) are constants at the top.
"""
import json, glob, re, sys, difflib, unicodedata
import pandas as pd

EXT_DIR = sys.argv[1] if len(sys.argv) > 1 else "data/derived/llm/claude_v1"   # which extraction run
OUT = sys.argv[2] if len(sys.argv) > 2 else "data/derived/analysis.csv"

REDUCED_LVEF = 50          # LVEF < 50 = reduced (2026 definition: "<50% unlikely to be normal"); confirmed by Michal
BORDERLINE = (50, 52)      # 50-52 flagged as borderline only: not an abnormality (Michal's decision)
DD_MIN_GRADE = 2           # R3 validity: a grade I mention firing an HF code is a pre-HF finding called HF
DD_MIN_GRADE_FOR_C = 1     # 2026 definition, Table 1: any abnormal diastolic function, with symptoms or signs, supports stage C (Michal's decision)
RESTING_ECHO_ONLY = True   # Michal's decision: a stress echo does not replace a resting echo, so it is not an echo report for this product


def is_echo(e):
    return bool(e["is_echo_report"]) and not (RESTING_ECHO_ONLY and e.get("doc_type") == "stress_echo")

T = pd.read_csv("data/raw/recommendations.csv")
RP = pd.read_csv("data/derived/v1_replay.csv").set_index("doc_id")
EX = {}
for f in glob.glob(f"{EXT_DIR}/*.json"):
    r = json.load(open(f)); EX[r["doc_id"]] = r


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z ]", " ", s)


def name_tokens(s):
    s = str(s or "")
    if "," in s:  # LAST, FIRST
        last, first = s.split(",", 1); s = first + " " + last
    return [t for t in norm(s).split() if len(t) > 1]


def name_match(doc_name, table_name):
    a, b = name_tokens(doc_name), name_tokens(table_name)
    if not a or not b:
        return None, 0.0
    ratio = difflib.SequenceMatcher(None, " ".join(sorted(a)), " ".join(sorted(b))).ratio()
    return ratio >= 0.8, round(ratio, 2)


MONTHS = {m: i for i, m in enumerate(["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}


def parse_dob(s):
    s = str(s or "")
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", s)
    if m: return f"{m.group(1)}-{m.group(2)}-{m.group(3)}"
    m = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", s)
    if m: return f"{m.group(3)}-{int(m.group(1)):02d}-{int(m.group(2)):02d}"
    m = re.search(r"([A-Za-z]{3})[a-z]*\.? (\d{1,2}),? (\d{4})", s)
    if m and m.group(1).lower() in MONTHS: return f"{m.group(3)}-{MONTHS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.search(r"(\d{1,2}) ([A-Za-z]{3})[a-z]* (\d{4})", s)
    if m and m.group(2).lower() in MONTHS: return f"{m.group(3)}-{MONTHS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    return None


GRADE = {"I": 1, "II": 2, "III": 3}
rows = []
for _, t in T[T.doc_id.isin(EX)].iterrows():
    d = t.doc_id; e = EX[d]["extraction"]; rp = RP.loc[d]
    pdoc = e["patient_in_document"] or {}
    nm, ratio = name_match(pdoc.get("name"), t.patient_name)
    dob_doc = parse_dob(pdoc.get("dob"))
    dob_match = None if dob_doc is None else (dob_doc == t.dob)
    mrn_match = None if not pdoc.get("mrn") else (str(pdoc["mrn"]).strip() == t.patient_id)
    # identity, judged on name + DOB together (MRN alone is not enough: 4 wrong-patient docs carry the card's MRN)
    if dob_match is False and nm is True:
        identity = "namesake_different_dob"          # same name, different person
    elif nm is False and dob_match is not True:
        identity = "different_patient"
    elif nm is False and dob_match is True:
        identity = "same_patient_name_variant"
    elif mrn_match is False:
        identity = "same_patient_mrn_discrepancy"    # name + DOB match, MRN digits differ
    else:
        identity = "match"
    wrong_patient = identity in ("different_patient", "namesake_different_dob")
    name_typo = identity == "same_patient_name_variant"

    lv = e["lvef_current_pct"]
    lv_reduced = lv is not None and lv < REDUCED_LVEF
    lv_border = lv is not None and BORDERLINE[0] <= lv <= BORDERLINE[1]
    ddg = GRADE.get(e["diastolic_grade"], 0)
    fp = e["filling_pressure_elevated"] is True
    sysdys_lv = any(m["type"] == "systolic" and m["assertion"] == "present" and m["ventricle"] in ("LV", "unknown") for m in e["dysfunction_mentions"])
    structural = [s for s in e["structural_findings"]]
    functional_abn = lv_reduced or fp or ddg >= DD_MIN_GRADE_FOR_C or sysdys_lv
    any_abn = functional_abn or bool(structural) or ddg == 1

    hfa = [m["assertion"] for m in e["hf_mentions"]]
    hf_dx_doc = any(a in ("affirmed_current", "historical", "form_checked") for a in hfa)
    hf_reader = "reader_supports" in hfa
    sx = [s for s in e["symptoms_signs"] if s["assertion"] in ("present", "historical")]
    tx = e["hf_therapy"]
    # stage C evidence inside the document (2026 Universal Definition, Table 1 + permanence, e280-e281)
    stage_c = hf_dx_doc or (functional_abn and (bool(sx) or bool(tx) or hf_reader))
    if not is_echo(e) and not stage_c:
        stage = "not_echo_no_hf_evidence"
    elif stage_c:
        stage = "stage_C"
    elif functional_abn or structural or ddg == 1:
        stage = "stage_B_only"   # Table 1: structural change or abnormal function (grade I DD included), no symptoms
    else:
        stage = "no_cardiac_abnormality"

    # validity of each v1 rule that fired
    r1_valid = bool(rp.R1) and lv_reduced
    r2_valid = bool(rp.R2) and any(a in ("affirmed_current", "historical", "reader_supports", "form_checked") for a in hfa)
    r3_valid = bool(rp.R3) and (sysdys_lv or any(m["type"] == "diastolic" and m["assertion"] == "present" and GRADE.get(m["grade"], 0) >= DD_MIN_GRADE for m in e["dysfunction_mentions"]))

    # spurious reasons per rule (what made a rule fire without a real finding)
    r1_why = None
    if rp.R1 and not r1_valid:
        reasons = str(rp.r1_reasons or "")
        if lv is None and not is_echo(e): r1_why = "ef_text_in_non_echo_document"
        elif "decimal_fraction" in reasons: r1_why = "decimal_ef_units_bug"
        elif "misparsed_number" in reasons: r1_why = "misparsed_number"
        elif "boilerplate_threshold" in reasons: r1_why = "drug_or_contrast_label_threshold"
        elif "rvef" in reasons: r1_why = "rvef_linked_as_ef"
        elif "prior_study" in reasons: r1_why = "prior_study_ef"
        elif "range_low_end" in reasons: r1_why = "range_low_end"
        elif lv_border or (lv is not None and lv >= REDUCED_LVEF): r1_why = "other_value_linked"
        else: r1_why = "other"
    r2_why = None
    if rp.R2 and not r2_valid:
        for a in ("form_unchecked", "drug_warning_or_boilerplate", "negated", "indication_or_question", "family_history", "other"):
            if a in hfa: r2_why = a; break
        r2_why = r2_why or "mention_not_extracted"
    r3_why = None
    if rp.R3 and not r3_valid:
        dm = e["dysfunction_mentions"]
        if any(m["assertion"] == "negated" for m in dm) and not any(m["assertion"] == "present" for m in dm): r3_why = "negated"
        elif any(m["type"] == "diastolic" and m["grade"] == "I" and m["assertion"] == "present" for m in dm): r3_why = "grade_I_diastolic_dysfunction"
        elif any(m["assertion"] in ("possible_or_indeterminate",) for m in dm): r3_why = "indeterminate"
        elif any(m["ventricle"] == "RV" for m in dm): r3_why = "rv_only"
        elif any(m["assertion"] in ("historical", "other") for m in dm): r3_why = "family_or_other_context"
        else: r3_why = "other"

    rows.append({
        "doc_id": d, "patient_id": t.patient_id, "rule_label": t.logic_triggered, "provider_action": t.provider_action,
        "rejection_reason": t.rejection_reason,
        "R1_fired": bool(rp.R1), "R2_fired": bool(rp.R2), "R3_fired": bool(rp.R3),
        "doc_type": e["doc_type"], "is_echo_report": is_echo(e), "multiple_documents": e["contains_multiple_documents"],
        "name_in_doc": pdoc.get("name"), "name_in_table": t.patient_name, "name_similarity": ratio,
        "dob_in_doc": dob_doc, "dob_in_table": t.dob, "dob_match": dob_match, "mrn_match": mrn_match,
        "identity_check": identity, "wrong_patient": wrong_patient, "name_variant": name_typo,
        "lvef_current_pct": lv, "prior_lvef_pct": e["prior_lvef_pct"], "lvef_reduced": lv_reduced, "lvef_borderline": lv_border,
        "diastolic_grade": e["diastolic_grade"], "filling_pressure_elevated": e["filling_pressure_elevated"],
        "lv_systolic_dysfunction": sysdys_lv, "structural_findings": "|".join(structural),
        "hf_assertions": "|".join(sorted(set(hfa))), "hf_documented_in_doc": hf_dx_doc, "reader_supports_hf": hf_reader,
        "symptoms_signs": "|".join(sorted({s["item"].lower() for s in sx})), "hf_therapy": "|".join(sorted({x["drug_or_device"].lower() for x in tx})),
        "hf_mimics": "|".join(sorted({m["type"] for m in e["hf_mimics"]})),
        "reader_conclusion": e["reader_conclusion"],
        "stage_2026": stage,
        "R1_valid": r1_valid if rp.R1 else None, "R1_spurious_reason": r1_why,
        "R2_valid": r2_valid if rp.R2 else None, "R2_spurious_reason": r2_why,
        "R3_valid": r3_valid if rp.R3 else None, "R3_spurious_reason": r3_why,
        "any_rule_valid": r1_valid or r2_valid or r3_valid,
        "best_evidence_quote": e["best_evidence_quote"], "llm_notes": e["notes"],
        "llm_model": EX[d]["meta"]["model_version"], "prompt_version": EX[d]["meta"]["prompt_version"],
    })

A = pd.DataFrame(rows)


PREHF_REASONS = {"grade_I_diastolic_dysfunction", "range_low_end"}  # a real finding that is pre-HF (stage B), not HF


def primary_cause(r):
    """One primary failure point per suggestion, in pipeline order (design doc steps 2 -> 7)."""
    if r.wrong_patient: return "1 Ingestion: wrong patient"
    if not r.is_echo_report: return "2 Classifier: not an echo report"
    if r.any_rule_valid or r.stage_2026 == "stage_C":
        if r.stage_2026 == "stage_C":
            return "5 Justified: HF documented in the document"
        return "4 Rule design: pre-HF (stage B) finding called HF"
    why = {r.R1_spurious_reason, r.R2_spurious_reason, r.R3_spurious_reason} - {None, ""}
    why = {w for w in why if isinstance(w, str)}
    if why & PREHF_REASONS and r.stage_2026 == "stage_B_only":
        return "4 Rule design: pre-HF (stage B) finding called HF"
    return "3 Rules fired on text that is not a finding"


A["primary_cause"] = A.apply(primary_cause, axis=1)
ORDER = ["form_unchecked", "drug_warning_or_boilerplate", "drug_or_contrast_label_threshold", "negated",
         "indication_or_question", "family_history", "family_or_other_context", "decimal_ef_units_bug",
         "misparsed_number", "rvef_linked_as_ef", "prior_study_ef", "indeterminate", "grade_I_diastolic_dysfunction",
         "range_low_end", "other_value_linked", "rv_only", "other", "mention_not_extracted", "ef_text_in_non_echo_document"]


def trigger_reasons(r):
    w = [x for x in (r.R1_spurious_reason, r.R2_spurious_reason, r.R3_spurious_reason) if isinstance(x, str)]
    return "|".join(sorted(set(w), key=ORDER.index))


A["spurious_trigger_reasons"] = A.apply(trigger_reasons, axis=1)
SPEC = re.compile(r"(systolic|diastolic|HFrEF|HFpEF|HFmrEF|HFimpEF|reduced ejection|preserved ejection|acute on chronic)", re.I)
A["hf_type_stated_in_doc"] = [any(SPEC.search(m["quote"]) for m in EX[d]["extraction"]["hf_mentions"]
                                  if m["assertion"] in ("affirmed_current", "historical", "reader_supports", "indication_or_question"))
                              for d in A.doc_id]
A.to_csv(OUT, index=False)
if OUT != "data/derived/analysis.csv":
    sys.exit(0)
cols = ["doc_id", "patient_id", "rule_label", "provider_action", "rejection_reason", "doc_type", "is_echo_report",
        "multiple_documents", "name_in_doc", "dob_in_doc", "identity_check", "wrong_patient", "lvef_current_pct", "prior_lvef_pct",
        "diastolic_grade", "filling_pressure_elevated", "lv_systolic_dysfunction", "structural_findings",
        "hf_assertions", "symptoms_signs", "hf_therapy", "hf_mimics", "reader_conclusion", "stage_2026",
        "R1_fired", "R1_valid", "R1_spurious_reason", "R2_fired", "R2_valid", "R2_spurious_reason",
        "R3_fired", "R3_valid", "R3_spurious_reason", "hf_type_stated_in_doc", "spurious_trigger_reasons", "primary_cause", "best_evidence_quote", "llm_notes",
        "llm_model", "prompt_version"]
A[cols].to_csv("outputs/extracted_table.csv", index=False)
print(A.primary_cause.value_counts().sort_index())
print(pd.crosstab(A.primary_cause, A.provider_action, margins=True))
