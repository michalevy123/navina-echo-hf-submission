"""Full run of the v1 prompt through the Anthropic Message Batches API (half price), then validation.

usage: python3 src/12_batch_extract.py submit|poll|collect --out data/derived/llm/claude_v1
Invalid or failed items are listed for a synchronous re-run with src/10_llm_extract.py.
"""
import argparse, json, os, sys, time
sys.path.insert(0, os.path.dirname(__file__))
import llm
import anthropic, jsonschema

ap = argparse.ArgumentParser()
ap.add_argument("action", choices=["submit", "poll", "collect"])
ap.add_argument("--out", required=True)
ap.add_argument("--model", default="claude-sonnet-5-5")
ap.add_argument("--prompt", default="v1")
ap.add_argument("--run-id", default="run1")
ap.add_argument("--max-wait", type=int, default=540)
a = ap.parse_args()

client = anthropic.Anthropic()
system = open(f"prompts/extract_{a.prompt}_system.md").read()
schema = json.load(open(f"prompts/extract_{a.prompt}_schema.json"))
phash = llm.prompt_hash(system + json.dumps(schema, sort_keys=True))
sys_full = system + "\n\nReturn ONLY one JSON object (no prose, no code fences) that validates against this JSON Schema:\n" + json.dumps(schema)
state_f = a.out + "_batch.json"
os.makedirs(a.out, exist_ok=True)

if a.action == "submit":
    docs = [json.loads(l) for l in open("data/raw/documents.jsonl")]
    todo = [d for d in docs if not os.path.exists(f"{a.out}/{d['doc_id']}.json")]
    reqs = [{"custom_id": d["doc_id"], "params": {
        "model": a.model, "max_tokens": 8000, "output_config": {"effort": "medium"},
        "system": [{"type": "text", "text": sys_full, "cache_control": {"type": "ephemeral"}}],
        "messages": [{"role": "user", "content": f"Document ID: {d['doc_id']}\n\n<document>\n{d['text']}\n</document>"}]}}
        for d in todo]
    b = client.messages.batches.create(requests=reqs)
    json.dump({"batch_id": b.id, "n": len(reqs)}, open(state_f, "w"))
    print("submitted", b.id, len(reqs))

elif a.action == "poll":
    bid = json.load(open(state_f))["batch_id"]
    t0 = time.time()
    while True:
        b = client.messages.batches.retrieve(bid)
        print(b.processing_status, dict(b.request_counts), flush=True)
        if b.processing_status == "ended" or time.time() - t0 > a.max_wait:
            break
        time.sleep(30)

elif a.action == "collect":
    bid = json.load(open(state_f))["batch_id"]
    ok, bad, cost = 0, [], 0.0
    for res in client.messages.batches.results(bid):
        d = res.custom_id
        if res.result.type != "succeeded":
            bad.append((d, res.result.type)); continue
        m = res.result.message
        text = "".join(c.text for c in m.content if c.type == "text")
        try:
            out = llm._parse_json(text); jsonschema.validate(out, schema)
        except Exception as e:
            bad.append((d, repr(e)[:120])); continue
        u = m.usage
        meta = {"provider": "anthropic", "api": "batch", "model_requested": a.model, "model_version": m.model,
                "effort": "medium", "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0, "stop_reason": m.stop_reason,
                "prompt_version": a.prompt, "prompt_hash": phash, "run_id": a.run_id}
        cost += llm.cost_usd(meta) / 2
        json.dump({"doc_id": d, "extraction": out, "meta": meta}, open(f"{a.out}/{d}.json", "w"), indent=1)
        ok += 1
    open(a.out + "_retry_ids.txt", "w").write("".join(x[0] + "\n" for x in bad))
    print(f"collected {ok}, failed/invalid {len(bad)}, est. cost ${cost:.2f} (batch price)")
    for x in bad[:10]:
        print("BAD", x)
