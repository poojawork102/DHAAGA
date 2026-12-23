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

MODEL = os.environ.get("GEMINI_MODEL", "gemini-flash-latest")
SKIP = ("lite", "image", "tts", "live", "audio", "embed", "thinking", "exp")
RPM = int(os.environ.get("GEMINI_RPM", "12"))
TIMEOUT_MS = 8000

_calls: list[float] = []
_cache: dict[str, dict] = {}
_client = None
last_error: str | None = None   # shown on /health (type + short message, never the key)


def configured() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


def _pick_model(client) -> str | None:
    """If the configured name is unknown to this key, choose the newest plain Flash model it offers."""
    names = []
    for m in client.models.list():
        name = m.name.split("/")[-1]
        actions = getattr(m, "supported_actions", None) or []
        if "flash" in name and "generateContent" in actions and not any(k in name for k in SKIP):
            names.append(name)
    stable = [n for n in names if "preview" not in n]
    pool = sorted(stable or names, reverse=True)
    return pool[0] if pool else None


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
        cfg = types.GenerateContentConfig(response_mime_type="application/json", temperature=0.2)
        _calls.append(time.time())
        try:
            resp = _client.models.generate_content(model=MODEL, contents=parts, config=cfg)
        except Exception as e:
            if "NOT_FOUND" not in str(e) and "404" not in str(e):
                raise
            picked = _pick_model(_client)
            if not picked:
                raise
            MODEL = picked
            _calls.append(time.time())
            resp = _client.models.generate_content(model=MODEL, contents=parts, config=cfg)
        out = json.loads(resp.text)
        if not isinstance(out, dict):
            last_error = "reply was not a JSON object"
            return None
        _cache[key] = out
        last_error = None
        return out
    except Exception as e:
        last_error = f"{type(e).__name__}: {str(e)[:200]}"
        return None


def available_models() -> list[str]:
    """Names of models this key can call with generateContent (for choosing GEMINI_MODEL)."""
    if not configured():
        return []
    from google import genai
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return sorted(m.name.split("/")[-1] for m in client.models.list()
                  if "generateContent" in (getattr(m, "supported_actions", None) or []))
