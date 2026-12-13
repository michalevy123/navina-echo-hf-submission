"""Clinical validation: Gemini end-to-end clinical labels (src/52) vs v2 (src/50, Claude extraction + code), and both vs Michal.
Writes outputs/clinical_validation.csv (per document) and prints agreement tables."""
import glob, json
import pandas as pd

rows_ = [dict(doc_id=j["doc_id"], labeller="gemini", **j["labels"]) for j in (json.load(open(f)) for f in glob.glob("data/derived/llm/gemini_clinical_v1/*.json"))]
rows_ += [dict(doc_id=j["doc_id"], labeller="claude_agent", **j["labels"]) for j in (json.load(open(f)) for f in glob.glob("data/derived/llm/claude_agent_clinical_v1/*.json"))]
G = pd.DataFrame(rows_).set_index("doc_id")
G = G.rename(columns={"insight_level": "level"}).astype(str).replace({"NA": "", "None": ""})
V = pd.read_csv("outputs/v2_insights.csv", dtype=str).fillna("").set_index("doc_id")
M = pd.read_csv("data/derived/v2_labels_michal.csv", dtype=str).fillna("").set_index("doc_id")
M["side"] = M.side.replace({"Uncertain": "Uncertain"})

ids = G.index
rows = []
for f in ["level", "hf_type", "side", "acuity"]:
    v, g = V.loc[ids, f], G.loc[ids, f]
    both = (v != "") | (g != "")
    rows.append(dict(field=f, comparison="Second labeller vs v2", n=int(both.sum()), agree=int((v[both] == g[both]).sum())))
    m_ids = [d for d in M.index if d in ids]
    sel = [d for d in m_ids if M.loc[d, f] != "" and (f != "acuity" or M.loc[d, "level"] == "4")]
    rows.append(dict(field=f, comparison="Second labeller vs Michal", n=len(sel), agree=int(sum(G.loc[d, f] == M.loc[d, f] for d in sel))))
    rows.append(dict(field=f, comparison="v2 vs Michal", n=len(sel), agree=int(sum(V.loc[d, f] == M.loc[d, f] for d in sel))))
S = pd.DataFrame(rows); S["agreement"] = (S.agree / S.n).round(3)
print(S.to_string(index=False))
print("\nlevel, Gemini (rows) x v2 (columns):")
print(pd.crosstab(G.loc[ids, "level"], V.loc[ids, "level"]))
print("\nby labeller (level vs v2):", G.assign(v2=V.loc[ids, "level"]).groupby("labeller").apply(lambda x: f"{(x.level == x.v2).sum()}/{len(x)}").to_dict())
out = pd.DataFrame({"labeller": G.labeller, "gemini_level": G.level, "v2_level": V.loc[ids, "level"], "michal_level": M.level.reindex(ids).fillna(""),
                    "gemini_type": G.hf_type, "v2_type": V.loc[ids, "hf_type"], "gemini_rationale": G.rationale})
out.to_csv("outputs/clinical_validation.csv")
print("\nlevel disagreements Gemini vs v2:")
print(out[out.gemini_level != out.v2_level][["gemini_level", "v2_level", "michal_level", "gemini_rationale"]].to_string())
