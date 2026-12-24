"""
ratelimit.py — simple sliding-window rate limits (per user, or per IP before sign-in).

EXPLAIN (for Q&A): limits come from security_policy.json ("login": 8 per minute, "ai": 20, others 240).
They are kept in memory per server instance, which is enough for a prototype; production would use a
shared store such as Redis so limits hold across every instance.
"""

import time
from collections import defaultdict, deque

from fastapi import HTTPException

from app.security import policy

_hits: dict[tuple[str, str], deque] = defaultdict(deque)


def check(group: str, who: str) -> None:
    n, per = policy.policy()["rate_limits"][group]
    q, now = _hits[(group, who)], time.time()
    while q and now - q[0] > per:
        q.popleft()
    if len(q) >= n:
        raise HTTPException(429, f"Too many requests. Try again in {int(per - (now - q[0])) + 1} seconds.")
    q.append(now)


def reset() -> None:
    _hits.clear()
