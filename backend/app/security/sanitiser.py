"""
sanitiser.py — masks identifiers before anything leaves DHAAGA, and puts them back afterwards.

EXPLAIN (for Q&A):
  Pseudonymise: the same value always gets the same placeholder within one request (GSTIN_001,
  SUPPLIER... -> PARTY_001), so the AI can still reason about "the same supplier".
  Redact: phone, email, bank details, Aadhaar become [PHONE] etc. and are never restored.
  Block: secrets (API keys, tokens, database URLs) stop the request outright.
  Amounts, dates, tax rates and rule numbers are kept, so GST arithmetic is unchanged.
  The placeholder -> original map lives only in memory for this one request. It is never logged,
  stored or sent; restore() uses it to show the real names to the person who asked.
"""

import re
from dataclasses import dataclass, field

from app.security import detectors, policy

PLACEHOLDER = re.compile(r"\b(?:GSTIN|PAN|UNIT|REF|PARTY|INVOICE)_\d{3}\b")
REDACT_LABEL = {"aadhaar": "[AADHAAR]", "phone": "[PHONE]", "email": "[EMAIL]", "ifsc": "[IFSC]",
                "bank_account": "[BANK_ACCOUNT]", "upi": "[UPI]"}
PREFIX = {"gstin": "GSTIN", "pan": "PAN", "unit_code": "UNIT", "reference": "REF", "party": "PARTY",
          "invoice": "INVOICE"}


@dataclass
class Masked:
    text: str
    mapping: dict[str, str] = field(default_factory=dict, repr=False)   # placeholder -> original
    counts: dict[str, int] = field(default_factory=dict)
    blocked: list[str] = field(default_factory=list)                    # kinds that force BLOCK


class Session:
    """One per gateway request, so placeholders stay consistent across several text fields."""

    def __init__(self):
        self._by_value: dict[tuple[str, str], str] = {}
        self._n: dict[str, int] = {}
        self.mapping: dict[str, str] = {}

    def _placeholder(self, kind: str, value: str) -> str:
        key = (kind, value)
        if key not in self._by_value:
            p = PREFIX[kind]
            self._n[p] = self._n.get(p, 0) + 1
            ph = f"{p}_{self._n[p]:03d}"
            self._by_value[key] = ph
            self.mapping[ph] = value
        return self._by_value[key]

    def mask(self, text: str, known: dict[str, str] | None = None) -> Masked:
        hits = detectors.find(text, known)
        out, last, counts, blocked = [], 0, {}, []
        for h in hits:
            act = policy.action(h.kind)
            counts[h.kind] = counts.get(h.kind, 0) + 1
            out.append(text[last:h.start])
            if act == "block":
                blocked.append(h.kind); out.append("[BLOCKED]")
            elif act == "pseudonymise" and h.kind in PREFIX:
                out.append(self._placeholder(h.kind, h.value))
            else:
                out.append(REDACT_LABEL.get(h.kind, "[REDACTED]"))
            last = h.end
        out.append(text[last:])
        return Masked("".join(out), self.mapping, counts, blocked)


def residual(text: str) -> list[str]:
    """Kinds still present after masking (placeholders are allowed). Empty means safe to send."""
    return sorted({h.kind for h in detectors.find(text) if not PLACEHOLDER.fullmatch(h.value)})


def restore(value, mapping: dict[str, str]):
    """Put real values back into an AI reply, for the authorised requester only."""
    if isinstance(value, str):
        return PLACEHOLDER.sub(lambda m: mapping.get(m.group(0), m.group(0)), value)
    if isinstance(value, list):
        return [restore(v, mapping) for v in value]
    if isinstance(value, dict):
        return {k: restore(v, mapping) for k, v in value.items()}
    return value
