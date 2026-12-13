"""Clinical validation: Gemini labels the 80 sample documents end to end, as Michal did (prompt clinical_label_v1),
with no access to our extraction or to v2. Output: data/derived/llm/gemini_clinical_v1/<doc_id>.json (+ meta)."""
import concurrent.futures as cf, json, os, sys
import pandas as pd
sys.path.insert(0, "src")
import llm

SYSTEM = open("prompts/clinical_label_v1_system.md").read()
E = lambda *v: {"type": "string", "enum": list(v)}
SCHEMA = {"type": "object", "properties": {
    "echo_report": E("Yes", "No"), "same_patient": E("Yes", "No", "Unsure"),
    "lvef_pct": {"type": ["number", "null"]},
    "diastolic_grade": E("Normal", "I", "II", "III", "Indeterminate", "Not reported"),
    "hf_named": E("Yes", "No", "Uncertain"), "symptoms_signs": E("Yes", "No"),
    "stage": E("C", "B", "No abnormality", "Not assessable"),
    "insight_level": E("DQ", "0", "1", "2", "3", "4"),
    "hf_type": E("HF with reduced EF", "HFpEF", "HF with improved EF", "Cannot tell", "NA"),
    "side": E("Left", "Right", "Biventricular", "Uncertain", "NA"),
    "acuity": E("Acute", "Chronic", "Acute on chronic", "Not stated", "NA"),
    "rationale": {"type": "string"}},
    "required": ["echo_report", "same_patient", "lvef_pct", "diastolic_grade", "hf_named", "symptoms_signs", "stage",
                 "insight_level", "hf_type", "side", "acuity", "rationale"]}
OUT = "data/derived/llm/gemini_clinical_v1"
os.makedirs(OUT, exist_ok=True)
R = pd.read_csv("data/raw/recommendations.csv").set_index("doc_id")
DOCS = {json.loads(l)["doc_id"]: json.loads(l)["text"] for l in open("data/raw/documents.jsonl")}
ids = [l.strip() for l in open("data/derived/validation_ids.txt") if l.strip()]
todo = [d for d in ids if not os.path.exists(f"{OUT}/{d}.json")]
print(len(ids), "requested,", len(todo), "to do", flush=True)


def one(d):
    user = (f"Patient the suggestion was shown for: {R.loc[d, 'patient_name']}, date of birth {R.loc[d, 'dob']}\n\n"
            f"<document>\n{DOCS[d]}\n</document>")
    out, meta = llm.call_gemini(SYSTEM, user, SCHEMA, models=("gemini-3.6-flash", "gemini-3.8-flash"))
    meta.update(prompt_version="clinical_label_v1", prompt_hash=llm.prompt_hash(SYSTEM + json.dumps(SCHEMA, sort_keys=True)), run_id="run1")
    json.dump({"doc_id": d, "labels": out, "meta": meta}, open(f"{OUT}/{d}.json", "w"), indent=1)


with cf.ThreadPoolExecutor(4) as ex:
    errs = [f for f in [ex.submit(one, d) for d in todo] if f.exception()]
print("errors:", len(errs), [str(f.exception())[:120] for f in errs[:3]])
