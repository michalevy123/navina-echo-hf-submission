"""Numbers quoted in the research plan: urgency candidates and no-action by v2 level.
Usage: python3 src/55_research_plan_numbers.py"""
import json, re
import pandas as pd

a = pd.read_csv("data/derived/analysis.csv")
v = pd.read_csv("outputs/v2_insights.csv")
m = a.merge(v[["doc_id", "level"]], on="doc_id")
e = m[m.level.isin(["1", "2", "3", "4"])]  # resting echo, same patient
docs = {d["doc_id"]: d["text"] for d in map(json.loads, open("data/raw/documents.jsonl"))}

ef = pd.to_numeric(e.lvef_current_pct, errors="coerce")
low = e[ef <= 35]
comm = [i for i in e.doc_id if re.search(r"(findings|results) (to be )?communicated", docs[i], re.I)]
crit = {k: sum(bool(re.search(p, docs[i], re.I) and not re.search(r"(no|without)[^.]{0,40}" + p, docs[i], re.I))
               for i in e.doc_id)
        for k, p in {"tamponade": "tamponade", "thrombus": "thrombus",
                     "severe valve": r"severe (aortic|mitral|tricuspid) (stenosis|regurgitation)"}.items()}
print("resting echoes, same patient:", len(e))
print("LVEF <=35%:", len(low), "| HF not documented in report:", int((~low.hf_documented_in_doc.astype(bool)).sum()))
print("reports stating results communicated:", len(comm))
print("non-negated critical findings (crude regex):", crit)
# The 4 thrombus hits were read by hand (DOC-BF4A89, DOC-2816ED, DOC-AA8A44, DOC-807216): all negated
# ("not seen", "None seen", "no ... thrombus"). No critical finding in this sample.
print(pd.crosstab(m.level, m.provider_action))
