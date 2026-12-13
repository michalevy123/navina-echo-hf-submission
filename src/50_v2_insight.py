"""Echo HF v2: the Clinical Insight panel (docs/03_v2_clinical_insight_spec.md).

Reads the existing LLM extraction (claude_v1) and the analysis table; every decision is made here in code.
Writes outputs/v2_insights.csv: one row per document with level, wording, HF type, side, acuity,
suggested ICD-10-CM code, rationale and evidence quote.
"""
import json, re, sys
import pandas as pd

# usage: python3 src/50_v2_insight.py [analysis.csv] [extraction dir] [output.csv]   (defaults: Claude run, all 1,000)
ANALYSIS, EXTRACT, OUT = (sys.argv[1:4] + ["data/derived/analysis.csv", "data/derived/llm/claude_v1", "outputs/v2_insights.csv"][len(sys.argv[1:4]):])
A = pd.read_csv(ANALYSIS).set_index("doc_id")
D = {json.loads(l)["doc_id"]: json.loads(l)["text"] for l in open("data/raw/documents.jsonl")}
E = {d: json.load(open(f"{EXTRACT}/{d}.json"))["extraction"] for d in A.index}

WORDING = {
    "DQ": "Data quality alert: this document may belong to another patient. No insight shown.",
    0: "Echo not assessable for heart failure",
    1: "No pre-HF or HF findings — no structural or functional abnormality on this echo",
    2: "Pre-HF (stage B) — findings without symptoms or signs of heart failure",
    3: "Possible HF (stage C) — findings raising suspicion of heart failure",
    4: "HF (stage C) — findings consistent with heart failure",
}
LIMITED = re.compile(r"technically limited|poor acoustic windows|cannot be reliably (quantified|assessed)|non-?diagnostic", re.I)
UNCERTAIN = re.compile(r"possible (early )?heart failure|heart failure cannot be excluded|cannot exclude heart failure|not definitive|nonspecific|borderline study", re.I)
ACUTE = re.compile(r"acute|decompensat|new[- ]onset|recent (hospital )?admission|volume overload|inpatient", re.I)
CHRONIC = re.compile(r"chronic|known heart failure|history of (known )?heart failure|maintained on", re.I)


def listy(v):
    return isinstance(v, str) and v not in ("", "[]")


def current_ef_is_range_across_50(e):
    cur = [v for v in e["ef_values"] if v["ventricle"] == "LV" and str(v["source"]).startswith("current")]
    return bool(cur) and all(v["value_pct_low"] is not None and v["value_pct_high"] is not None
                             and v["value_pct_low"] < 50 <= v["value_pct_high"] and v["value_pct_low"] != v["value_pct_high"] for v in cur)


def level_of(d, a, e, t):
    if a.wrong_patient: return "DQ"
    if not a.is_echo_report: return 0
    abnormal = a.stage_2026 in ("stage_C", "stage_B_only")
    sym = listy(a.symptoms_signs)
    grade_I_only = (str(a.diastolic_grade) == "I" and not a.lvef_reduced and a.filling_pressure_elevated is not True
                    and not a.lv_systolic_dysfunction and not listy(str(a.structural_findings)))
    if a.stage_2026 == "stage_C" and grade_I_only and not a.hf_documented_in_doc: return 3   # Michal: grade I + symptoms only = suspicion
    if a.stage_2026 == "stage_C": return 4
    if abnormal and sym: return 3                      # abnormality + symptoms, but not enough for stage C
    limited = LIMITED.search(t) or current_ef_is_range_across_50(e)   # incl. a visual LVEF range across 50 (e.g. 45-55%)
    if limited and sym and a.stage_2026 != "stage_C": return 3          # Michal: limited study with symptoms = suspicion, flagged
    if not abnormal and LIMITED.search(t): return 0    # limited study without symptoms
    if abnormal: return 2
    return 1


def hf_type(a, e):
    lv, prior = a.lvef_current_pct, e.get("prior_lvef_pct")
    if pd.isna(lv) or current_ef_is_range_across_50(e): return "Cannot tell"
    if prior is not None and prior <= 40 and lv > 40 and lv - prior >= 10: return "HF with improved EF"
    return "HF with reduced EF" if lv < 50 else "HFpEF"


RIGHT_CONGESTION = re.compile(r"dilated IVC|IVC[^.]{0,40}dilated|(elevated|raised) (RA|right atrial) pressure|RA pressure[^.]{0,20}(15|elevated)", re.I)


def side_if_documented(a, e, t=""):
    """Level 3: show the side only when ventricular dysfunction is documented (Michal: right HF is often clear at level 3)."""
    rv = any(m["type"] == "systolic" and m["ventricle"] == "RV" and m["assertion"] == "present" for m in e["dysfunction_mentions"]) \
        or "rv_dysfunction" in e["structural_findings"]
    lv = (not pd.isna(a.lvef_current_pct) and a.lvef_current_pct < 50) or bool(a.lv_systolic_dysfunction)
    rv = rv or bool(RIGHT_CONGESTION.search(t))   # same rule as level 4: right-sided congestion = right-sided
    return "Biventricular" if rv and lv else "Right" if rv else "Left" if lv else ""


def side(a, e, t=""):
    rv = any(m["type"] == "systolic" and m["ventricle"] == "RV" and m["assertion"] == "present" for m in e["dysfunction_mentions"]) \
        or "rv_dysfunction" in e["structural_findings"]
    lv = (not pd.isna(a.lvef_current_pct) and a.lvef_current_pct < 50) or bool(a.filling_pressure_elevated is True) \
        or str(a.diastolic_grade) in ("I", "II", "III") or listy(str(a.structural_findings))
    if not rv and not pd.isna(a.lvef_current_pct) and a.lvef_current_pct >= 50 and RIGHT_CONGESTION.search(t):
        return "Right"   # Michal: HFpEF with right-sided congestion is labelled right-sided
    return "Biventricular" if rv and lv else "Right" if rv else "Left"


def acuity(t, known_hf):
    """The synthetic reports carry no timing. Michal's convention: HF that looks new from the text counts as acute."""
    if re.search(r"acute on chronic", t, re.I): return "Acute on chronic"
    ac, ch = bool(ACUTE.search(t)), bool(CHRONIC.search(t))
    if ac and ch: return "Acute on chronic"
    if ac or (not ch and not known_hf): return "Acute"
    return "Chronic" if ch else "Not stated"


DIGIT = {"Not stated": "0", "Acute": "1", "Chronic": "2", "Acute on chronic": "3"}


def icd(level, typ, sd, acu, right_congestion=False):
    if level != 4: return ""
    if sd == "Right" and typ == "HFpEF" and right_congestion:
        return "I50.3" + DIGIT[acu]   # Michal: code HFpEF only; right-sided congestion is described in words, not coded
    if sd == "Right": return "I50.81" + DIGIT[acu]
    left = {"HF with reduced EF": "I50.2", "HFpEF": "I50.3"}.get(typ)
    if typ == "HF with improved EF": left = None
    code = (left + DIGIT[acu]) if left else "I50.9"
    return f"I50.82 + {code}" if sd == "Biventricular" and left else code


NICE = {"lv_dilation": "LV dilation", "la_enlargement": "left atrial enlargement", "lvh": "LV hypertrophy",
        "global_hypokinesis": "global hypokinesis", "significant_valve_disease": "significant valve disease",
        "rv_dysfunction": "reduced RV function", "wall_motion_abnormality": "a wall-motion abnormality",
        "lv_remodeling": "LV remodeling"}


def join(items):
    items = [i for i in items if i]
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1] if items else ""


RANK = ["reduced_lvef", "dd_III", "dd_II", "fp", "rv_dysfunction", "lv_dilation", "global_hypokinesis",
        "wall_motion_abnormality", "significant_valve_disease", "la_enlargement", "lvh", "dd_I", "lv_remodeling", "lvef"]


def ordered_findings(a, abnormal_only=False, e=None):
    """Findings in clinical order of importance (Michal: all of them, most important first)."""
    f = {}
    if not pd.isna(a.lvef_current_pct):
        rng = [v for v in (e or {}).get("ef_values", []) if v["ventricle"] == "LV" and str(v["source"]).startswith("current") and v["value_pct_low"] != v["value_pct_high"]]
        txt = f"visual LVEF {rng[0]['value_pct_low']:g}–{rng[0]['value_pct_high']:g}%" if e is not None and current_ef_is_range_across_50(e) and rng else f"LVEF {a.lvef_current_pct:g}%"
        f["reduced_lvef" if a.lvef_current_pct < 50 else "lvef"] = txt
    if str(a.diastolic_grade) in ("I", "II", "III"): f[f"dd_{a.diastolic_grade}"] = f"grade {a.diastolic_grade} diastolic dysfunction"
    if a.filling_pressure_elevated is True: f["fp"] = "elevated filling pressures"
    if listy(str(a.structural_findings)):
        for x in str(a.structural_findings).split("|"): f[x] = NICE.get(x, x.replace("_", " "))
    keys = [k for k in f if not (abnormal_only and k == "lvef")]
    return [f[k] for k in sorted(keys, key=lambda k: RANK.index(k) if k in RANK else len(RANK))]


def rationale(level, a, e, t):
    """One plain sentence for the clinician; the guideline basis lives in the spec, not in every panel."""
    if level == "DQ": return ""
    if level == 0:
        return "This study cannot assess heart failure: " + ("it is not a resting echo report." if not a.is_echo_report else "the report describes a technically limited study.")
    if level == 1: return "No structural or functional abnormality on this echo."
    f = ordered_findings(a, e=e)
    findings = join(f) or "Cardiac abnormality"
    findings = findings[0].upper() + findings[1:]
    sx = join(str(a.symptoms_signs).split("|")) if listy(a.symptoms_signs) else ""
    if level == 2:
        return f"{findings}, without documented symptoms or signs of heart failure."
    if level == 3:
        return f"{findings}, with {sx}, but the report does not establish heart failure; consider natriuretic peptides and clinical review."
    hfq = any(m["assertion"] in ("affirmed_current", "historical", "form_checked") for m in e["hf_mentions"])
    tx = [x["drug_or_device"] for x in e["hf_therapy"]]
    ctx = [f"{sx}" if sx else "", "documented heart failure" if hfq else "", f"treatment with {join(tx)}" if tx else ""]
    return f"{findings}, in a patient with {join(ctx)}." if any(ctx) else f"{findings}."


rows = []
for d, a in A.iterrows():
    e, t = E[d], D[d]
    lvl = level_of(d, a, e, t)
    typ = hf_type(a, e) if lvl in (3, 4) else ""
    sd = side(a, e, t) if lvl == 4 else side_if_documented(a, e, t) if lvl == 3 else ""
    acu = acuity(t, bool(a.hf_documented_in_doc)) if lvl == 4 else ""
    rc = bool(RIGHT_CONGESTION.search(t)) and sd == "Right" and typ == "HFpEF"
    rows.append(dict(doc_id=d, level=lvl, wording=WORDING[lvl], hf_type=typ, side=sd, acuity=acu,
                     icd10=icd(lvl, typ, sd, acu, rc),
                     rationale=rationale(lvl, a, e, t) + (" Right-sided congestion (dilated IVC or elevated RA pressure)." if rc else ""),
                     flag=("" if lvl == "DQ" else "Technically limited study" if LIMITED.search(t)
                           else "LVEF only as a visual range" if current_ef_is_range_across_50(e) else ""),
                     top3=" | ".join(ordered_findings(a, abnormal_only=True)[:3]) if lvl in (2, 3, 4) else "",
                     evidence_quote=e.get("best_evidence_quote") if lvl not in ("DQ", 0) else "",
                     v1_action=a.provider_action, v1_reason=a.rejection_reason, v1_primary_cause=a.primary_cause))
V = pd.DataFrame(rows)
V.to_csv(OUT, index=False)
print(V.level.astype(str).value_counts().sort_index().to_string())
