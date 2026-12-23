"""
model.py — scores one unit and explains the score in plain language.

EXPLAIN THIS FILE (for Q&A):
  score_unit() returns three things:
    score   0..1, how much the unit looks like fake-invoice fraud
    track   "friction" (nudge the owner), "review" (officer looks) or
            "fraud_review" (officer leads; suspension still needs 2 officers)
    reasons the top 3 features that pushed the score UP, in plain words,
            with their SHAP contribution, so the officer can disagree.

  Nothing here suspends anyone. It only produces a score and reasons.
"""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np
import xgboost as xgb

from app.features import FEATURES, REASONS, compute_features, to_row

ML_DIR = Path(__file__).resolve().parents[1] / "ml"


@lru_cache(maxsize=1)
def _load():
    booster = xgb.Booster()
    booster.load_model(ML_DIR / "model.json")
    card = json.loads((ML_DIR / "model_card.json").read_text())
    return booster, card


def reload_model() -> None:
    """Call after retraining so the next score uses the new model."""
    _load.cache_clear()


def score_features(features: dict) -> dict:
    booster, card = _load()
    dm = xgb.DMatrix(np.array([to_row(features)]), feature_names=FEATURES)
    score = float(booster.predict(dm)[0])

    # SHAP values: one per feature + a final "bias" column we drop.
    contribs = booster.predict(dm, pred_contribs=True)[0][:-1]
    ranked = sorted(zip(FEATURES, contribs), key=lambda fc: fc[1], reverse=True)
    reasons = [
        {"feature": f, "reason": REASONS[f], "value": features[f], "push": round(float(c), 3)}
        for f, c in ranked[:3] if c > 0
    ]

    t = card["thresholds"]
    if score < t["friction_below"]:
        track = "friction"
    elif score > t["fraud_above"]:
        track = "fraud_review"
    else:
        track = "review"
    return {"score": round(score, 3), "track": track, "reasons": reasons,
            "model_version": card["version"]}


def score_unit(unit: dict, returns: list[dict]) -> dict:
    features = compute_features(unit, returns)
    return {"unit_id": unit["unit_id"], "features": features, **score_features(features)}
