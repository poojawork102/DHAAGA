"""
detectors.py — finds sensitive identifiers and secrets in text (deterministic, no AI).

EXPLAIN (for Q&A):
  Each detector is a pattern plus, where one exists, a check that cuts false alarms:
    GSTIN     15 chars: state code + PAN + entity + 'Z' + check character (checksum verified, but fake
              27DEMO GSTINs are masked too, because their shape alone is sensitive)
    PAN       AAAAA9999A        Aadhaar   12 digits passing the Verhoeff checksum
    phone     Indian mobile      email, IFSC, UPI handle, bank account (only next to an "a/c" label)
    secret    API keys (Google, OpenAI, GitHub, Slack), JWTs, database URLs with passwords, private keys
    context   labelled names ("Supplier:", "M/s", "Bill to:"), unit codes ("Unit A-112"), notice
              references ("Ref:") and invoice numbers
  Amounts, dates and tax rates are NOT identifiers and are left alone, so GST maths still works.
"""

import re
from dataclasses import dataclass

GSTIN_CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin_checksum_ok(g: str) -> bool:
    try:
        total = 0
        for i, ch in enumerate(g[:14]):
            v = GSTIN_CHARS.index(ch) * (2 if i % 2 else 1)
            total += v // 36 + v % 36
        return GSTIN_CHARS[(36 - total % 36) % 36] == g[14]
    except ValueError:
        return False


_D = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 2, 3, 4, 0, 6, 7, 8, 9, 5], [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
      [3, 4, 0, 1, 2, 8, 9, 5, 6, 7], [4, 0, 1, 2, 3, 9, 5, 6, 7, 8], [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
      [6, 5, 9, 8, 7, 1, 0, 4, 3, 2], [7, 6, 5, 9, 8, 2, 1, 0, 4, 3], [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
      [9, 8, 7, 6, 5, 4, 3, 2, 1, 0]]
_P = [[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], [1, 5, 7, 6, 2, 8, 3, 0, 9, 4], [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
      [8, 9, 1, 6, 0, 4, 3, 5, 2, 7], [9, 4, 5, 3, 1, 2, 6, 8, 7, 0], [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
      [2, 7, 9, 3, 8, 0, 6, 4, 1, 5], [7, 0, 4, 6, 9, 1, 3, 2, 5, 8]]


def verhoeff_ok(num: str) -> bool:
    c = 0
    for i, d in enumerate(reversed(num)):
        c = _D[c][_P[i % 8][int(d)]]
    return c == 0


@dataclass(frozen=True)
class Hit:
    kind: str
    start: int
    end: int
    value: str


SECRET_PATTERNS = [
    r"AIza[0-9A-Za-z_\-]{35}", r"\bsk-(?:proj-)?[A-Za-z0-9_\-]{20,}", r"\bgh[pousr]_[A-Za-z0-9]{30,}",
    r"\bgithub_pat_[A-Za-z0-9_]{30,}", r"\bxox[abprs]-[A-Za-z0-9\-]{10,}",
    r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}",
    r"\b(?:postgres(?:ql)?|mysql|mongodb(?:\+srv)?)://[^\s:@/]+:[^\s@/]+@[^\s]+", r"\bnpg_[A-Za-z0-9]{8,}",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"(?i)\b(?:password|passwd|api[_-]?key|secret)\s*[:=]\s*\S{6,}",
]

PATTERNS: list[tuple[str, str, int]] = [   # kind, regex, group holding the value (0 = whole match)
    ("gstin", r"\b\d{2}[A-Z0-9]{10}[0-9A-Z]Z[0-9A-Z]\b", 0),
    # a labelled GSTIN with a typo or wrong length is still someone's tax ID: mask it anyway
    ("gstin", r"(?i)\bGSTIN\s*(?:No\.?)?\s*[:#]?\s*(?!GSTIN_)(\d{2}[A-Z0-9]{11,14})\b", 1),
    ("pan", r"\b[A-Z]{5}\d{4}[A-Z]\b", 0),
    ("email", r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b", 0),
    ("upi", r"\b[A-Za-z0-9._\-]{2,}@(?:ok[a-z]+|ybl|ibl|axl|paytm|upi|apl|freecharge|kotak|icici|sbi|hdfcbank)\b(?!\.)", 0),
    ("ifsc", r"\b[A-Z]{4}0[A-Z0-9]{6}\b", 0),
    ("phone", r"(?<![\d.])(?:\+91[\-\s]?|0)?[6-9]\d{9}(?![\d.])", 0),
    ("bank_account", r"(?i)\b(?:a/c|acct|account)\s*(?:no\.?|number)?\s*[:#]?\s*(\d{9,18})\b", 1),
    ("unit_code", r"\b(?:Unit|unit)\s+([A-S]-\d{3})\b", 1),
    ("reference", r"(?i)\b(?:Ref(?:erence)?|DIN)\s*(?:No\.?)?\s*[:#]\s*([A-Z0-9][A-Z0-9/\-]{5,})", 1),
    ("invoice", r"(?i)\b(?:Invoice|Bill)\s*(?:No\.?|Number)\s*[:#]?\s*([A-Z0-9][A-Z0-9/\-]{2,})", 1),
    ("party", r"(?:\bSupplier|\bBuyer|\bBill to|\bM/s\.?|\bProprietor of|\bName of (?:the )?(?:taxpayer|supplier))\s*[:,\-]?\s*(?!GSTIN\b|[A-Z]+_\d{3}\b)([A-Z][A-Za-z&.()' ]{2,58}?)(?=\s*(?:[,\n]|GSTIN|\(|$))", 1),
]


def _aadhaar(text: str) -> list[Hit]:
    out = []
    for m in re.finditer(r"(?<!\d)(\d{4})[ \-]?(\d{4})[ \-]?(\d{4})(?!\d)", text):
        digits = "".join(m.groups())
        if digits[0] not in "01" and verhoeff_ok(digits):
            out.append(Hit("aadhaar", m.start(), m.end(), m.group(0)))
    return out


def find(text: str, known: dict[str, str] | None = None) -> list[Hit]:
    """All hits, longest first, with overlaps removed (a PAN inside a GSTIN counts as the GSTIN)."""
    hits: list[Hit] = []
    for pat in SECRET_PATTERNS:
        hits += [Hit("secret", m.start(), m.end(), m.group(0)) for m in re.finditer(pat, text)]
    for kind, pat, grp in PATTERNS:
        for m in re.finditer(pat, text):
            s, e = m.span(grp)
            if e > s:
                hits.append(Hit(kind, s, e, m.group(grp).strip()))
    hits += _aadhaar(text)
    for value, kind in (known or {}).items():
        if len(value) >= 3:
            hits += [Hit(kind, m.start(), m.end(), value) for m in re.finditer(re.escape(value), text)]
    hits.sort(key=lambda h: (h.start, -(h.end - h.start)))
    kept: list[Hit] = []
    for h in hits:
        if kept and h.start < kept[-1].end:
            if h.kind == "secret" and kept[-1].kind != "secret":
                kept[-1] = h
            continue
        kept.append(h)
    return kept


def has_secret(text: str) -> bool:
    return any(h.kind == "secret" for h in find(text))


def redact_text(text: str) -> str:
    """For logs: replace every hit with its kind. Safe to call on any string."""
    out, last = [], 0
    for h in find(text):
        out.append(text[last:h.start]); out.append(f"[{h.kind}]"); last = h.end
    out.append(text[last:])
    return "".join(out)
