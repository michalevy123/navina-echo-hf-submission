"""Run the v1 extraction prompt over documents, one JSON file per document (resumable).

usage: python3 src/10_llm_extract.py --provider claude|gemini --out data/derived/llm/<name> [--ids file] [--workers N]
"""
import argparse, json, os, sys, time, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(__file__))
import llm

ap = argparse.ArgumentParser()
ap.add_argument("--provider", required=True, choices=["claude", "gemini"])
ap.add_argument("--model", default=None)
ap.add_argument("--out", required=True)
ap.add_argument("--ids", default=None, help="file with one doc_id per line; default = all")
ap.add_argument("--workers", type=int, default=8)
ap.add_argument("--prompt", default="v1")
ap.add_argument("--run-id", default="run1")
a = ap.parse_args()

system = open(f"prompts/extract_{a.prompt}_system.md").read()
schema = json.load(open(f"prompts/extract_{a.prompt}_schema.json"))
phash = llm.prompt_hash(system + json.dumps(schema, sort_keys=True))
docs = {json.loads(l)["doc_id"]: json.loads(l)["text"] for l in open("data/raw/documents.jsonl")}
ids = [l.strip() for l in open(a.ids)] if a.ids else sorted(docs)
os.makedirs(a.out, exist_ok=True)
todo = [d for d in ids if not os.path.exists(f"{a.out}/{d}.json")]
print(f"{len(ids)} requested, {len(todo)} to do", flush=True)


def one(doc_id):
    user = f"Document ID: {doc_id}\n\n<document>\n{docs[doc_id]}\n</document>"
    t0 = time.time()
    if a.provider == "claude":
        out, meta = llm.call_claude(system, user, schema, model=a.model or "claude-sonnet-5-5")
    else:
        out, meta = llm.call_gemini(system, user, schema)
    meta.update(prompt_version=a.prompt, prompt_hash=phash, run_id=a.run_id, seconds=round(time.time() - t0, 1))
    tmp = f"{a.out}/{doc_id}.json.tmp"
    json.dump({"doc_id": doc_id, "extraction": out, "meta": meta}, open(tmp, "w"), indent=1)
    os.replace(tmp, f"{a.out}/{doc_id}.json")
    return meta


cost, done, errs = 0.0, 0, []
with cf.ThreadPoolExecutor(a.workers) as ex:
    futs = {ex.submit(one, d): d for d in todo}
    for f in cf.as_completed(futs):
        try:
            m = f.result(); cost += llm.cost_usd(m); done += 1
            if done % 25 == 0:
                print(f"{done}/{len(todo)} done, est. cost ${cost:.2f}", flush=True)
        except Exception as e:
            errs.append((futs[f], repr(e)[:200]))
print(f"finished {done}, errors {len(errs)}, est. cost ${cost:.2f}")
for e in errs[:10]:
    print("ERR", e)
