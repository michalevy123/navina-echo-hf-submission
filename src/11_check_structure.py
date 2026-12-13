"""Structural checks on an extraction run (no LLM): verbatim quotes, EF values vs a regex re-parse.

usage: python3 src/11_check_structure.py data/derived/llm/<run>
"""
import json, glob, re, sys, unicodedata, collections

run = sys.argv[1]
docs = {json.loads(l)["doc_id"]: json.loads(l)["text"] for l in open("data/raw/documents.jsonl")}


def norm(s):
    s = unicodedata.normalize("NFKC", s or "")
    s = s.replace("–", "-").replace("—", "-").replace("’", "'")
    return re.sub(r"\s+", " ", s).strip().lower()


def quotes(e):
    for k in ["ef_values", "hf_mentions", "dysfunction_mentions", "symptoms_signs", "hf_therapy",
              "natriuretic_peptide", "hf_mimics"]:
        for it in e.get(k) or []:
            yield k, it.get("quote")
    if e.get("best_evidence_quote"):
        yield "best_evidence_quote", e["best_evidence_quote"]


EF_RX = re.compile(r"(?:LVEF|\bEF\b|ejection fraction)[^0-9\n]{0,40}?(\d{1,2}(?:\.\d+)?|0\.\d+)\s*(?:[-–to ]+\s*(\d{1,2}))?\s*%?", re.I)

stats = collections.Counter()
bad_quotes, ef_miss = [], []
for f in sorted(glob.glob(f"{run}/*.json")):
    r = json.load(open(f)); d = r["doc_id"]; e = r["extraction"]; T = norm(docs[d])
    for field, q in quotes(e):
        stats["quotes"] += 1
        if q and norm(q) in T:
            stats["quotes_verbatim"] += 1
        else:
            bad_quotes.append((d, field, q))
    # every LLM EF value must be findable in the text (as % or decimal)
    for ev in e.get("ef_values") or []:
        stats["ef_values"] += 1
        lo = ev.get("value_pct_low")
        cands = set()
        for m in EF_RX.finditer(docs[d]):
            v = float(m.group(1)); cands.add(round(v * 100) if v < 1 else round(v))
            if m.group(2): cands.add(int(m.group(2)))
        nums = {round(float(x) * 100) if float(x) < 1 else round(float(x)) for x in re.findall(r"\d+(?:\.\d+)?", ev.get("quote", "")) if float(x) <= 100}
        if lo is not None and (round(lo) in cands or round(lo) in nums):
            stats["ef_values_confirmed"] += 1
        else:
            ef_miss.append((d, ev.get("quote"), lo))
    # lvef_current within the doc's LV values
    lv = e.get("lvef_current_pct")
    if lv is not None:
        stats["lvef_current"] += 1
        if any(ev.get("ventricle") == "LV" and ev.get("value_pct_low") is not None and ev["value_pct_low"] <= lv <= (ev.get("value_pct_high") or ev["value_pct_low"]) for ev in e["ef_values"]):
            stats["lvef_current_consistent"] += 1

print(dict(stats))
print(f"verbatim quote rate: {stats['quotes_verbatim']}/{stats['quotes']} = {stats['quotes_verbatim']/max(1,stats['quotes']):.1%}")
print(f"EF values confirmed by regex/quote: {stats['ef_values_confirmed']}/{stats['ef_values']}")
print(f"lvef_current consistent with an LV value: {stats['lvef_current_consistent']}/{stats['lvef_current']}")
for b in bad_quotes[:15]:
    print("QUOTE NOT FOUND", b)
for b in ef_miss[:10]:
    print("EF NOT CONFIRMED", b)
json.dump({"stats": stats, "bad_quotes": bad_quotes, "ef_miss": ef_miss}, open(f"{run}_structure_check.json", "w"), indent=1)
