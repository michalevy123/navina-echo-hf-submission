"""Precision / recall / F1 for v2 against the independent references: Michal's 30 blind labels and the second labeller (80)."""
import glob, json, math
import pandas as pd

V = pd.read_csv("outputs/v2_insights.csv", dtype=str).fillna("").set_index("doc_id")
M = pd.read_csv("data/derived/v2_labels_michal.csv", dtype=str).fillna("").set_index("doc_id").level
S = pd.Series({j["doc_id"]: j["labels"]["insight_level"] for j in (json.load(open(f)) for f in glob.glob("data/derived/llm/*_clinical_v1/*.json"))})


def wilson(k, n, z=1.96):
    if n == 0: return (float("nan"),) * 2
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def binary(pred, ref, name):
    tp = int(((pred) & (ref)).sum()); fp = int(((pred) & (~ref)).sum()); fn = int(((~pred) & (ref)).sum())
    p = tp / (tp + fp) if tp + fp else float("nan"); r = tp / (tp + fn) if tp + fn else float("nan")
    f1 = 2 * p * r / (p + r) if p + r else float("nan")
    pl, ph = wilson(tp, tp + fp); rl, rh = wilson(tp, tp + fn)
    return dict(task=name, TP=tp, FP=fp, FN=fn, precision=round(p, 3), precision_95CI=f"{pl:.2f}-{ph:.2f}",
                recall=round(r, 3), recall_95CI=f"{rl:.2f}-{rh:.2f}", F1=round(f1, 3))


rows = []
for refname, ref in [("Michal (30)", M), ("Second labeller (80)", S)]:
    v = V.level.loc[ref.index]
    for name, cls in [("HF suggested (level 4)", {"4"}), ("HF concern (level 3-4)", {"3", "4"}),
                      ("Pre-HF (level 2)", {"2"}), ("No findings (level 1)", {"1"}), ("Not assessable (level 0)", {"0"}),
                      ("Data quality alert", {"DQ"})]:
        rows.append(dict(reference=refname, **binary(v.isin(cls), ref.isin(cls), name)))
    rows.append(dict(reference=refname, **binary(pd.Series(True, index=ref.index), ref.isin({"4"}), "v1: HF suggested on every card")))
T = pd.DataFrame(rows)
T["TN"] = [ (30 if r.startswith("Michal") else 80) - a - b - c for r, a, b, c in zip(T.reference, T.TP, T.FP, T.FN)]
T["specificity"] = (T.TN / (T.TN + T.FP)).round(3)
T.to_csv("outputs/v2_metrics.csv", index=False)
print(T.to_string(index=False))
for refname, ref in [("Michal (30)", M), ("Second labeller (80)", S)]:
    print("\n", refname, "confusion (rows = reference, columns = v2):")
    print(pd.crosstab(ref, V.level.loc[ref.index]))

acc = []
for refname, ref in [("Michal (30)", M), ("Second labeller (80)", S)]:
    v = V.level.loc[ref.index]
    for name, a in [("v2 level (6 classes)", v == ref), ("v2 HF suggested yes/no", v.isin({"4"}) == ref.isin({"4"})),
                    ("v2 HF concern yes/no", v.isin({"3", "4"}) == ref.isin({"3", "4"})), ("v1 HF yes/no", ref.isin({"4"}))]:
        k, n = int(a.sum()), len(a); lo, hi = wilson(k, n)
        acc.append(dict(reference=refname, measure=name, correct=k, n=n, accuracy=round(k / n, 3), CI95=f"{lo:.2f}-{hi:.2f}"))
A = pd.DataFrame(acc); A.to_csv("outputs/v2_accuracy.csv", index=False); print("\n", A.to_string(index=False))
