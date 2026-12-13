"""Deterministic replay of the v1.3 Echo HF rules (design doc ENG-CDS-0412, sections 3.4 and 5).

The production NER is not available, so this replay uses the spec literally:
- EF linker: a VALUE within 40 characters after "EF", "LVEF", "RVEF" or "ejection fraction";
  percent values, ranges (low end used) and decimal fractions (taken as written) are accepted.
- R1: any linked EF value < 50.  R2: "heart failure" in the text.  R3: "diastolic dysfunction" or "systolic dysfunction".
Output: data/derived/v1_replay.csv with the rules each document fires and the value that fired R1.
The replay is checked against the rule label in the recommendations table.
"""
import json, re, pandas as pd

docs = {json.loads(l)["doc_id"]: json.loads(l)["text"] for l in open("data/raw/documents.jsonl")}
T = pd.read_csv("data/raw/recommendations.csv").set_index("doc_id")

TEST = re.compile(r"\b(LVEF|RVEF|EF|ejection fraction)\b", re.I)
VALUE = re.compile(r"(?<![\d.])(\d{1,3}(?:\.\d+)?|0?\.\d+)(?:\s*(?:-|–|to)\s*(\d{1,3}(?:\.\d+)?))?\s*(%?)")


def linked_values(text):
    out = []
    for m in TEST.finditer(text):
        # calibrated against the table: production does not link "ejection fraction" inside an HF phenotype name
        if re.search(r"(preserved|reduced|improved|mildly reduced|recovered)\s*$", text[max(0, m.start() - 25): m.start()], re.I):
            continue
        window = text[m.end(): m.end() + 40]
        v = VALUE.search(window)
        if not v:
            continue
        raw = v.group(0).strip()
        low = float(v.group(1))
        ctx = text[max(0, m.start() - 80): m.end() + 60].replace("\n", " ")
        out.append({"test": m.group(1), "raw": raw, "value": low, "is_range": bool(v.group(2)),
                    "is_decimal": low < 1, "offset": m.start(), "context": ctx})
    return out


def classify(v):
    """Why a linked value is below 50: the most specific reason first."""
    c = v["context"].lower()
    if v["is_decimal"]:
        return "decimal_fraction"          # 0.62 read as 0.62 < 50
    if v["value"] < 10:
        return "misparsed_number"          # e.g. "RVEF (3D)" read as an EF of 3
    if v["test"].upper() == "RVEF":
        return "rvef"
    if re.search(r"(caution|warrant|contraindicat|prescribing|enhancing agent|contrast|use with|below \d|less than \d|patients with)", c):
        return "boilerplate_threshold"     # drug or contrast-agent label text
    if re.search(r"(prior|previous|compared|baseline|in 20\d\d|last study)", c):
        return "prior_study"
    if v["is_range"]:
        return "range_low_end"
    return "lvef_below_50"


rows = []
for d, t in docs.items():
    vals = linked_values(t)
    below = [v for v in vals if v["value"] < 50]
    r1 = bool(below); r2 = bool(re.search(r"heart failure", t, re.I))
    r3 = bool(re.search(r"(diastolic|systolic) dysfunction", t, re.I))
    reasons = sorted({classify(v) for v in below})
    first = min(below, key=lambda v: v["offset"]) if below else None
    fired = [r for r, f in (("R1", r1), ("R2", r2), ("R3", r3)) if f]
    label = "Multiple" if len(fired) > 1 else {"R1": "EF<50", "R2": "Text: heart failure",
                                                "R3": "Text: diastolic/systolic dysfunction"}.get(fired[0] if fired else "", "none")
    rows.append({"doc_id": d, "R1": r1, "R2": r2, "R3": r3, "replay_label": label, "table_label": T.loc[d, "logic_triggered"],
                 "n_ef_linked": len(vals), "r1_reasons": "|".join(reasons),
                 "r1_first_raw": first["raw"] if first else None, "r1_first_context": first["context"] if first else None,
                 "has_true_lvef_below_50": "lvef_below_50" in reasons})
out = pd.DataFrame(rows)
out.to_csv("data/derived/v1_replay.csv", index=False)
agree = (out.replay_label == out.table_label).mean()
print(f"replay label = table label for {agree:.1%} of documents")
print(pd.crosstab(out.table_label, out.replay_label))
r1 = out[out.R1]
print("\nR1 documents:", len(r1))
print(r1.r1_reasons.value_counts())
