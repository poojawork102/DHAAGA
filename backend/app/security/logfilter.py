"""
logfilter.py — removes identifiers and secrets from every log line before it is written.

EXPLAIN (for Q&A): installed on the root, uvicorn and httpx loggers in main.py. Even if some code logs a
notice, a token or a database URL by mistake, the line is rewritten to "[gstin]", "[secret]" etc.
"""

import logging

from app.security.detectors import redact_text


class RedactFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        try:
            msg = record.getMessage()
        except Exception:
            return True
        clean = redact_text(msg)
        if clean != msg:
            record.msg, record.args = clean, ()
        return True


def install() -> None:
    f = RedactFilter()
    for name in ("", "uvicorn", "uvicorn.error", "uvicorn.access", "httpx", "fastapi"):
        lg = logging.getLogger(name)
        if not any(isinstance(x, RedactFilter) for x in lg.filters):
            lg.addFilter(f)
        for h in lg.handlers:
            if not any(isinstance(x, RedactFilter) for x in h.filters):
                h.addFilter(f)
