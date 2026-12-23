"""
train.py — trains the fraud-vs-friction model (task T9 on the Autonomy Map).

EXPLAIN THIS FILE (for Q&A):
  * Model: XGBoost, a set of small decision trees. Good on tabular data,
    fast, and it can explain itself.
  * Explanations: XGBoost's built-in `pred_contribs=True` returns SHAP values,
    i.e. how much each feature pushed the score up or down. That's where the
    "top reasons" on every flag come from. No extra library needed.
  * What we optimise for: FEW WRONGFUL FLAGS on honest units, because a wrong
    flag freezes wages. So we report false positives on friction units
    separately, not just overall accuracy.
  * The model only SCORES. An officer leads every fraud call and suspension
    needs two officers. The model never decides.

Run:  python backend/ml/train.py          (needs backend/data/training.csv)
Out:  backend/ml/model.json  (the trained model)
      backend/ml/model_card.json  (metrics + thresholds, shown in the demo)
"""

import csv
import json
import sys
from pathlib import Path

import numpy as np
import xgboost as xgb
from sklearn.metrics import precision_score, recall_score, roc_auc_score
from sklearn.model_selection import train_test_split

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.features import FEATURES  # noqa: E402

# Score bands (also used by app/model.py). Officers can tune these.
THRESHOLDS = {"friction_below": 0.35, "fraud_above": 0.70}


def load(path: Path, extra: list[dict] | None = None):
    rows = list(csv.DictReader(open(path)))
    if extra:  # officer overrides fed back in (the "learns from errors" loop)
        rows += extra
    X = np.array([[float(r[f]) for f in FEATURES] for r in rows])
    y = np.array([int(r["is_fraud"]) for r in rows])
    arche = np.array([r.get("archetype", "override") for r in rows])
    return X, y, arche


def train(extra: list[dict] | None = None, version: str = "v1") -> dict:
    X, y, arche = load(ROOT / "data" / "training.csv", extra)
    X_tr, X_te, y_tr, y_te, _, a_te = train_test_split(
        X, y, arche, test_size=0.25, random_state=42, stratify=y)

    model = xgb.XGBClassifier(
        n_estimators=200, max_depth=3, learning_rate=0.1,
        subsample=0.9, colsample_bytree=0.9, eval_metric="logloss", random_state=42)
    model.fit(X_tr, y_tr)

    p = model.predict_proba(X_te)[:, 1]
    flagged = p >= THRESHOLDS["fraud_above"]
    friction = a_te == "friction"
    card = {
        "version": version,
        "features": FEATURES,
        "thresholds": THRESHOLDS,
        "test_cases": int(len(y_te)),
        "auc": round(float(roc_auc_score(y_te, p)), 3),
        "precision_at_fraud_band": round(float(precision_score(y_te, flagged)), 3),
        "recall_at_fraud_band": round(float(recall_score(y_te, flagged)), 3),
        # The number that matters most for SDG 8: honest-but-messy units wrongly put in the fraud band.
        "wrongful_flags_per_100_friction_units": round(100 * float(flagged[friction].mean()), 2),
        "note": "Trained on synthetic data only. Needs a department pilot on real data before use.",
    }
    model.save_model(ROOT / "ml" / "model.json")
    (ROOT / "ml" / "model_card.json").write_text(json.dumps(card, indent=2))
    return card


if __name__ == "__main__":
    print(json.dumps(train(), indent=2))
