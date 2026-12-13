"""Compare the official export and our conversion against the browser's rendered text (innerText).
Per document: words missing, extra (glued) words, and order agreement. Writes data/derived/text_fidelity/compare.csv
"""
import json, re, difflib, collections
import pandas as pd

tok = lambda s: re.findall(r"[a-z0-9%.\u2610\u2611\u2612/]+", s.lower().replace("\u2013", "-"))
rows, glued_ex, missing_ex = [], collections.Counter(), collections.Counter()
for l in open("data/derived/text_fidelity/texts.jsonl"):
    r = json.loads(l); B = tok(r["browser"]); Bset = collections.Counter(B)
    rec = {"doc_id": r["doc_id"], "n_browser": len(B)}
    for k in ("official", "ours"):
        X = tok(r[k]); Xc = collections.Counter(X)
        missing = Bset - Xc; extra = Xc - Bset
        sm = difflib.SequenceMatcher(None, B, X, autojunk=False)
        rec[f"{k}_missing"] = sum(missing.values()); rec[f"{k}_extra"] = sum(extra.values())
        rec[f"{k}_order_ratio"] = round(sm.ratio(), 4)
        if k == "official":
            for w in extra: glued_ex[w] += extra[w]
            for w in missing: missing_ex[w] += missing[w]
    rows.append(rec)
C = pd.DataFrame(rows); C.to_csv("data/derived/text_fidelity/compare.csv", index=False)
print(C.describe().round(3).to_string())
for k in ("official", "ours"):
    print(k, "docs with any missing word:", (C[f"{k}_missing"] > 0).sum(), "| with extra:", (C[f"{k}_extra"] > 0).sum(),
          "| order ratio <0.99:", (C[f"{k}_order_ratio"] < 0.99).sum())
print("most common extra tokens in official:", glued_ex.most_common(25))
print("most common missing tokens in official:", missing_ex.most_common(25))
