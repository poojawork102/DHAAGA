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

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from app import gemini
from app.db import connect, counts, db_url, seed
from app.model import _load as load_model
from app.model import score_unit
from app.routes import router

ROOT = Path(__file__).resolve().parents[1]

app = FastAPI(title="DHAAGA API", version="0.3.0",
              description="Synthetic data only. GSTINs starting 27DEMO are fake.")

app.include_router(router)  # Day 3 loop endpoints: see routes.py

# The Next.js frontend (another Vercel project) calls this API from the browser.
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.environ.get("ALLOWED_ORIGINS", "*").split(","),
    allow_methods=["GET", "POST", "PATCH"],
    allow_headers=["*"],
)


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
            "gemini_configured": bool(os.environ.get("GEMINI_API_KEY")),
            "gemini_model": gemini.MODEL, "gemini_last_error": gemini.last_error}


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


@app.get("/units")
def list_units():
    c = cluster()
    out = []
    for uid, u in c["units"].items():
        s = score_unit(u, c["returns"][uid])
        out.append({**public_unit(u), "score": s["score"], "track": s["track"]})
    return sorted(out, key=lambda x: -x["score"])


@app.get("/units/{unit_id}/score")
def unit_score(unit_id: str):
    c = cluster()
    u = c["units"].get(unit_id)
    if not u:
        raise HTTPException(404, f"Unknown unit {unit_id}")
    return score_unit(u, c["returns"][unit_id])
