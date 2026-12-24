"""
main.py — the DHAAGA API (FastAPI). Vercel finds `app` here and runs it as a Python function.

EXPLAIN THIS FILE (for Q&A):
  Day 2 endpoints:
    GET /health                 is the API up, is the database reachable, which model is active
    GET /model/card             the model's test metrics and thresholds (shown in the officer console)
    GET /model/card/real        the same method benchmarked on real Indian audit data (UCI)
    GET /units                  the synthetic cluster, with each unit's score and track
    GET /units/{unit_id}/score  one unit: score, track (friction / review / fraud_review), top-3 reasons
  Day 3 endpoints (Prevent, Resolve, gates, ledger, KPIs) live in routes.py.
  Day 4 adds Triage (two keys) and Protect jobs.

  Nothing in this API suspends, files or moves anyone without the human gate in gates.py.
"""

import json
import os

from dotenv import load_dotenv

load_dotenv()   # local runs read backend/.env; on Vercel the env vars are set in the project
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware

from app import auth
from app.security import gateway, policy as sec_policy
from app.security.logfilter import install as install_log_redaction
from app.db import connect, counts, db_url, seed
from app.model import _load as load_model
from app.model import score_unit
from app.routes import router

ROOT = Path(__file__).resolve().parents[1]

app = FastAPI(title="DHAAGA API", version="0.4.0",
              description="Synthetic data only. GSTINs starting 27DEMO are fake.")

app.include_router(router)  # loop endpoints: see routes.py
install_log_redaction()     # identifiers and secrets never reach the logs

# The website forwards /api/* to this API from its own server, so browsers never call it cross-site.
# Only origins listed in ALLOWED_ORIGINS (comma-separated) may; by default none.
_origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip()]
if _origins:
    app.add_middleware(CORSMiddleware, allow_origins=_origins, allow_methods=["GET", "POST", "PATCH"],
                       allow_headers=["Authorization", "Content-Type"])


@app.exception_handler(Exception)
async def safe_errors(request: Request, exc: Exception):
    """Never send stack traces or internal messages (which can echo data) to the browser."""
    import logging
    logging.getLogger("dhaaga").error("Unhandled %s on %s", type(exc).__name__, request.url.path)
    return JSONResponse(status_code=500, content={"detail": "Something went wrong on the server. Try again."})


@lru_cache(maxsize=1)
def cluster() -> dict:
    """Synthetic cluster from the repo. Day 3 moves reads to Postgres; this stays as a fallback."""
    data = json.loads((ROOT / "data" / "cluster.json").read_text())
    returns: dict[str, list] = {}
    for r in data["returns"]:
        returns.setdefault(r["unit_id"], []).append(r)
    units = {u["unit_id"]: u for u in data["units"]}
    return {"units": units, "returns": returns}


_seed_checked = False


def db_status() -> str:
    """Connect, and on the first call per instance load the synthetic cluster if the DB is empty."""
    global _seed_checked
    if not db_url():
        return "not configured"
    try:
        if not _seed_checked:
            seed(truncate=False)
            _seed_checked = True
        with connect() as conn:
            conn.execute("SELECT 1")
        return "ok"
    except Exception as e:  # report, don't crash /health
        return f"error: {type(e).__name__}"


@app.get("/db/counts")
def db_counts():
    """Row counts per table, so the demo can show the data really lives in Postgres."""
    if db_status() != "ok":
        raise HTTPException(503, "database not available")
    return counts()


@app.get("/")
def root():
    return {"name": "DHAAGA API", "docs": "/docs", "health": "/health"}


@app.get("/health")
def health():
    _, card = load_model()
    return {"status": "ok", "database": db_status(), "model_version": card["version"],
            "security": gateway.status()}


@app.get("/model/card")
def model_card():
    _, card = load_model()
    return card


@app.get("/model/card/real")
def model_card_real():
    """Same method benchmarked on real Indian audit data (UCI, 777 firms)."""
    path = Path(__file__).resolve().parent.parent / "ml" / "model_card_real.json"
    if not path.exists():
        raise HTTPException(404, "real-data benchmark not run yet")
    return json.loads(path.read_text())


def public_unit(u: dict) -> dict:
    """Never send the hidden archetype / is_fraud label to the frontend."""
    hidden = {"archetype", "is_fraud", "careful"}
    return {k: v for k, v in u.items() if k not in hidden}


def _claims(authorization: str | None) -> dict:
    try:
        return auth.claims_from_header(authorization)
    except auth.AuthError as e:
        raise HTTPException(e.status, e.msg)


def _anon(u: dict, s: dict) -> dict:
    """Another business's unit, as an owner or CA sees it: a block on the map, nothing more."""
    import hashlib
    return {"unit_id": "anon-" + hashlib.sha256(("dhaaga|" + u["unit_id"]).encode()).hexdigest()[:6],
            "looms": u["looms"], "track": s["track"], "anonymous": True}


@app.get("/units")
def list_units(authorization: str | None = Header(default=None)):
    """Officers and the DIC see every unit. An owner sees their own unit in full and others anonymised;
    a CA sees assigned clients in full and others anonymised. No GSTINs or scores of other businesses."""
    who = _claims(authorization)
    c = cluster()
    out = []
    for uid, u in c["units"].items():
        s = score_unit(u, c["returns"][uid])
        full = who["role"] in ("officer", "dic") or sec_policy.may_act_for_unit(who, uid)
        out.append({**public_unit(u), "score": s["score"], "track": s["track"]} if full else _anon(u, s))
    return sorted(out, key=lambda x: -x.get("score", -1))


@app.get("/units/{unit_id}/score")
def unit_score(unit_id: str, authorization: str | None = Header(default=None)):
    """Score reasons and features: officers for any unit; an owner or CA only for their own units.
    The DIC works on jobs, not fraud signals, so gets no reasons."""
    who = _claims(authorization)
    c = cluster()
    u = c["units"].get(unit_id)
    if not u:
        raise HTTPException(404, f"Unknown unit {unit_id}")
    if who["role"] == "dic" or (who["role"] != "officer" and not sec_policy.may_act_for_unit(who, unit_id)):
        raise HTTPException(403, "You can't see this unit's risk details")
    return score_unit(u, c["returns"][unit_id])
