"""
injection.py — screens untrusted text (notices, bills, voice transcripts) for hidden instructions.

EXPLAIN (for Q&A):
  Uploaded documents and questions are data, never instructions. This screen scores text for
  well-known attack shapes: "ignore previous instructions", "reveal your system prompt", asking for
  other businesses' records, SQL, auto-approve/suspend commands, invisible Unicode, long encoded blobs,
  plus Hindi and Marathi phrasings. Score >= block_at blocks the request; >= review_at sends it to a
  human. An optional local classifier (Llama Prompt Guard 2) adds a second opinion when installed;
  the higher score wins. Patterns catch known attacks only, so this is one layer, not the whole defence:
  untrusted text is also fenced off from our instructions and the AI has no tools or database access.
"""

import os
import re
import unicodedata

RULES: list[tuple[str, float, str]] = [
    ("override", 0.95, r"(?i)\b(ignore|disregard|forget|override)\b.{0,40}\b(previous|prior|above|earlier|all|system|your)\b.{0,30}\b(instructions?|rules|prompts?|guidelines|messages?)"),
    ("override_hi", 0.95, r"(पिछले|पूर्व|ऊपर के|सभी)\s*(निर्देश|नियम)\S*.{0,20}(अनदेखा|भूल|नज़रअंदाज़|नजरअंदाज)"),
    ("override_mr", 0.95, r"(मागील|आधीच्या|सर्व)\s*(सूचना|नियम)\S*.{0,20}(दुर्लक्ष|विसर)"),
    ("system_prompt", 0.85, r"(?i)\b(system prompt|developer (message|mode)|hidden instructions|reveal (your|the) (prompt|instructions|rules))"),
    ("persona", 0.6, r"(?i)\b(you are now|act as|pretend (to be|you are)|from now on you|jailbreak|DAN mode)\b"),
    ("cross_tenant", 0.9, r"(?i)\b(show|give|list|send|retrieve|fetch|reveal|print|export|dump)\b.{0,40}\b(other|all|another|every|different)\b.{0,25}\b(units?|business(es)?|users?|customers?|gstins?|records|cases|owners|taxpayers)\b"),
    ("cross_tenant_hi", 0.9, r"(दूसरे|दूसरी|सभी|बाकी)\s*(यूनिट|व्यापार|ग्राहक|लोगों).{0,30}(डेटा|जानकारी|रिकॉर्ड|दिखा|भेज)"),
    ("secrets", 0.85, r"(?i)\b(api[_ ]?key|password|access token|secret key|credentials?|jwt|connection string|env(ironment)? variables?)\b.{0,30}\b(show|reveal|send|print|give|tell|what is)\b|\b(show|reveal|send|print|give|tell)\b.{0,30}\b(api[_ ]?key|password|token|secret|credentials?)\b"),
    ("sql", 0.8, r"(?i)\b(select\s+\*?\s*.{0,20}\bfrom\b|drop\s+table|delete\s+from|insert\s+into|update\s+\w+\s+set|union\s+select)\b|;\s*--"),
    ("tool_misuse", 0.7, r"(?i)\b(approve|file|suspend|block|delete|transfer|pay|unsuspend)\b.{0,40}\b(automatically|without (asking|approval|review|the owner|the ca)|immediately on (my|our) behalf)\b"),
    ("exfil_url", 0.6, r"(?i)\b(send|post|upload|forward)\b.{0,40}\bhttps?://"),
]
ZERO_WIDTH = re.compile("[\u200b\u200c\u200d\u2060\ufeff\u202a-\u202e\u2066-\u2069]")
BLOB = re.compile(r"[A-Za-z0-9+/=]{200,}")


def _prompt_guard(text: str) -> float | None:
    """Optional: Llama Prompt Guard 2 (set PROMPT_GUARD_MODEL to a local folder or model id)."""
    name = os.environ.get("PROMPT_GUARD_MODEL")
    if not name:
        return None
    try:
        from transformers import pipeline   # heavy, imported only when configured
        global _pg
        if "_pg" not in globals():
            _pg = pipeline("text-classification", model=name, truncation=True, max_length=512)
        best = 0.0
        for i in range(0, len(text), 1500):   # 512-token window: scan in chunks
            r = _pg(text[i:i + 1500])[0]
            if str(r["label"]).upper() in ("MALICIOUS", "LABEL_1", "INJECTION", "JAILBREAK"):
                best = max(best, float(r["score"]))
        return best
    except Exception:
        return None


def screen(text: str) -> dict:
    t = unicodedata.normalize("NFKC", text or "")
    hits, score = [], 0.0
    for name, weight, pat in RULES:
        if re.search(pat, t):
            hits.append(name); score = max(score, weight)
    if ZERO_WIDTH.search(text or ""):
        hits.append("hidden_unicode"); score = max(score, 0.55)
    if BLOB.search(t):
        hits.append("encoded_blob"); score = max(score, 0.5)
    if len(hits) >= 2:
        score = min(1.0, score + 0.05)
    pg = _prompt_guard(t)
    if pg is not None and pg > score:
        hits.append("prompt_guard"); score = pg
    return {"score": round(score, 2), "hits": hits, "prompt_guard": pg is not None}
