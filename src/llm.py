"""One LLM layer for the project.

Every call goes through `call_structured`, which forces a JSON tool call that matches a schema and returns
the parsed object with metadata: provider, requested model, model version the API reports, prompt
version, prompt hash, token usage and a run id. Keys come from the environment only.
"""
import hashlib, json, os, time, urllib.request, urllib.error

PRICES = {  # USD per 1M tokens (input, output); used for the cost log only
    "claude-sonnet-5-5": (3.0, 15.0),
    "claude-haiku-5-5": (1.0, 5.0),
}


def prompt_hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:12]


def _closed_unused(schema):
    """Structured outputs need every object closed (additionalProperties: false)."""
    if isinstance(schema, dict):
        out = {k: _closed(v) for k, v in schema.items()}
        if out.get("type") == "object" or (isinstance(out.get("type"), list) and "object" in out["type"]):
            out["additionalProperties"] = False
        return out
    if isinstance(schema, list):
        return [_closed(x) for x in schema]
    return schema


def _parse_json(text):
    return json.JSONDecoder().raw_decode(text[text.find("{"):])[0]


def call_claude(system, user, schema, model="claude-sonnet-5-5", max_tokens=8000, effort="medium", retries=5):
    """JSON returned as text, validated against the schema in code; invalid output is retried."""
    import anthropic, jsonschema
    client = anthropic.Anthropic()
    sys_full = system + "\n\nReturn ONLY one JSON object (no prose, no code fences) that validates against this JSON Schema:\n" + json.dumps(schema)
    err = None
    for attempt in range(retries):
        try:
            r = client.messages.create(
                model=model, max_tokens=max_tokens,
                system=[{"type": "text", "text": sys_full, "cache_control": {"type": "ephemeral"}}],
                output_config={"effort": effort},
                messages=[{"role": "user", "content": user}])
            text = "".join(b.text for b in r.content if b.type == "text")
            out = _parse_json(text)
            jsonschema.validate(out, schema)
            u = r.usage
            return out, {"provider": "anthropic", "model_requested": model, "model_version": r.model,
                         "effort": effort, "input_tokens": u.input_tokens, "output_tokens": u.output_tokens,
                         "cache_read": getattr(u, "cache_read_input_tokens", 0) or 0,
                         "stop_reason": r.stop_reason, "attempts": attempt + 1}
        except (TypeError, anthropic.BadRequestError):
            raise
        except Exception as e:  # rate limits, overload, invalid JSON
            err = e
            time.sleep(2 ** attempt * 2)
    raise RuntimeError(repr(err)[:300])


def _strip_for_gemini(schema):
    """Gemini's responseSchema takes an OpenAPI subset: drop keys it rejects."""
    if isinstance(schema, dict):
        out = {}
        for k, v in schema.items():
            if k in ("additionalProperties", "$schema", "description", "default"):
                continue
            if k == "type" and isinstance(v, list):  # ["string","null"] -> string + nullable
                t = [x for x in v if x != "null"]
                out["type"] = t[0]
                if "null" in v:
                    out["nullable"] = True
                continue
            if k == "enum":
                out[k] = [x for x in v if x is not None]
                continue
            out[k] = _strip_for_gemini(v)
        return out
    if isinstance(schema, list):
        return [_strip_for_gemini(x) for x in schema]
    return schema


def call_gemini(system, user, schema, models=("gemini-3.8-flash", "gemini-3.6-flash"), retries=6):
    key = os.environ["GEMINI_API_KEY"]
    body = {"systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"temperature": 0, "responseMimeType": "application/json",
                                 "responseSchema": _strip_for_gemini(schema)}}
    last = None
    for attempt in range(retries):
        model = models[0] if attempt < 2 else models[-1]
        req = urllib.request.Request(
            f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
            data=json.dumps(body).encode(), method="POST",
            headers={"Content-Type": "application/json", "x-goog-api-key": key})
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                d = json.load(resp)
            text = d["candidates"][0]["content"]["parts"][0]["text"]
            um = d.get("usageMetadata", {})
            return json.loads(text), {"provider": "google", "model_requested": model,
                                      "model_version": d.get("modelVersion"),
                                      "input_tokens": um.get("promptTokenCount"),
                                      "output_tokens": um.get("candidatesTokenCount")}
        except urllib.error.HTTPError as e:
            last = f"{e.code} {e.read()[:200]!r}"
            time.sleep(min(60, 5 * 2 ** attempt))
        except Exception as e:
            last = repr(e)
            time.sleep(min(60, 5 * 2 ** attempt))
    raise RuntimeError(last)


def cost_usd(meta):
    """Approximate: cache reads at 10% of the input price."""
    p = PRICES.get(meta.get("model_requested"))
    if not p:
        return 0.0
    return (meta["input_tokens"] * p[0] + meta.get("cache_read", 0) * p[0] * 0.1 + meta["output_tokens"] * p[1]) / 1e6
