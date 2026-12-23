"""
gemini.py — the only place DHAAGA calls an LLM (Gemini Flash).

EXPLAIN (for Q&A), PRD 8.4 guardrails:
  - Synthetic data only is ever sent (fake 27DEMO GSTINs, made-up names).
  - The key lives in the GEMINI_API_KEY environment variable on Vercel, never in code.
  - Rate limit: at most GEMINI_RPM calls per minute per server instance (default 12).
  - Cache: the same prompt is answered once per instance.
  - Fallback: if Gemini is down, slow, rate-limited or not configured, the caller gets None and
    uses the pre-written answer for the demo case. Responses say source = "gemini" or "fallback",
    so we never pretend a fallback came from the AI.
  - Every output is shown to a human before it is used (the gates in gates.py enforce that).
"""

import hashlib
import json
import os
import time

MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
RPM = int(os.environ.get("GEMINI_RPM", "12"))
TIMEOUT_MS = 10000   # Gemini allows no less than 10 s per call

_calls: list[float] = []
_cache: dict[str, dict] = {}
_client = None
last_error: str | None = None   # shown on /health (type + short message, never the key)


def configured() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


# Tried in order. The first that answers is kept for this instance. A model that is unknown to the key
# (404), out of free quota (429) or overloaded (503) is skipped. GEMINI_MODEL, if set, is tried first.
CANDIDATES = [m for m in [os.environ.get("GEMINI_MODEL"), "gemini-2.5-flash", "gemini-3.5-flash-lite",
                          "gemini-3.1-flash-lite", "gemini-2.5-flash-lite", "gemini-3.5-flash"] if m]
TOTAL_BUDGET_S = 9    # stop trying models after this and use the fallback, so a demo step never stalls


def _allowed() -> bool:
    now = time.time()
    while _calls and now - _calls[0] > 60:
        _calls.pop(0)
    return len(_calls) < RPM


def ask_json(prompt: str, image: bytes | None = None, mime: str = "image/png") -> dict | None:
    """Ask Gemini for a JSON object. Returns None on any failure (caller falls back)."""
    global _client, last_error, MODEL
    if not configured():
        return None
    key = hashlib.sha256(prompt.encode() + (image or b"")).hexdigest()
    if key in _cache:
        return _cache[key]
    if not _allowed():
        return None
    try:
        from google import genai
        from google.genai import types
        if _client is None:
            _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"],
                                   http_options=types.HttpOptions(timeout=TIMEOUT_MS))
        parts = [prompt]
        if image:
            parts.insert(0, types.Part.from_bytes(data=image, mime_type=mime))
        order = [MODEL] + [m for m in CANDIDATES if m != MODEL]
        resp, errors, start = None, [], time.time()
        for name in order:
            if not _allowed() or time.time() - start > TOTAL_BUDGET_S:
                break
            cfg = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2)
            if name.startswith("gemini-2.5"):   # extraction and short explanations don't need "thinking"
                cfg.thinking_config = types.ThinkingConfig(thinking_budget=0)
            _calls.append(time.time())
            try:
                resp = _client.models.generate_content(model=name, contents=parts, config=cfg)
                MODEL = name
                break
            except Exception as e:
                msg = str(e)
                errors.append(f"{name}: {msg[:60]}")
                if not any(code in msg for code in ("404", "NOT_FOUND", "429", "RESOURCE_EXHAUSTED", "500", "INTERNAL", "503", "UNAVAILABLE",
                                                    "504", "DEADLINE", "imed out", "Timeout")):
                    raise
        if resp is None:
            last_error = "; ".join(errors)[:300] or "rate limit reached"
            return None
        out = _parse(resp.text)
        if not isinstance(out, dict):
            last_error = "reply was not a JSON object"
            return None
        _cache[key] = out
        last_error = None
        return out
    except Exception as e:
        last_error = f"{type(e).__name__}: {str(e)[:200]}"
        return None


def _parse(text: str):
    """Models sometimes wrap JSON in code fences or leave a trailing comma; accept both."""
    t = (text or "").strip()
    if t.startswith("```"):
        t = t.strip("`").split("\n", 1)[-1] if "\n" in t else t.strip("`")
        t = t.rsplit("```", 1)[0]
    try:
        return json.loads(t)
    except json.JSONDecodeError:
        import re
        return json.loads(re.sub(r",\s*([}\]])", r"\1", t))


def available_models() -> list[str]:
    """Names of models this key can call with generateContent (for choosing GEMINI_MODEL)."""
    if not configured():
        return []
    from google import genai
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return sorted(m.name.split("/")[-1] for m in client.models.list()
                  if "generateContent" in (getattr(m, "supported_actions", None) or []))
