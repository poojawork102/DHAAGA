"""
train_real.py — runs the SAME pipeline (XGBoost + SHAP reasons) on REAL labelled data.

EXPLAIN THIS FILE (for Q&A):
  Real GST returns are confidential (Section 158, CGST Act), so no public
  labelled GST fraud dataset exists. The closest real, public, labelled data
  is the UCI "Audit Data" set: 777 real Indian firms from the Auditor Office of
  India (2015-16), labelled as fraudulent / high-risk or not.

  We use it as a REAL-DATA BENCHMARK: it proves our method (tree model +
  per-case reasons + a strict threshold to avoid wrongful flags) works on real
  Indian firm data. The GST-specific model still runs on the calibrated
  synthetic cluster until a department pilot gives real GST labels.
  That gap is our research gap, stated honestly.

  Leakage guard: the dataset includes composite scores (Audit_Risk, Score,
  Inherent_Risk, ...) that the label was computed from. We DROP them and keep
  only raw risk factors, otherwise the model would just copy the answer.

Data: download "Audit Data" from https://archive.ics.uci.edu/dataset/475/audit+data
      and save audit_risk.csv to backend/data/real/audit_risk.csv
Run:  python ml/train_real.py
Out:  ml/model_card_real.json
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb
from sklearn.metrics import precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data" / "real" / "audit_risk.csv"

# Raw risk factors only (no composite scores derived from the label).
RAW = ["Sector_score", "PARA_A", "PARA_B", "TOTAL", "numbers", "Money_Value",
       "District_Loss", "History"]
LEAKY = ["Score", "Inherent_Risk", "CONTROL_RISK", "Detection_Risk", "Audit_Risk",
         "Score_A", "Score_B", "Score_MV", "Risk_A", "Risk_B", "Risk_C", "Risk_D",
         "RiSk_E", "Risk_F", "PROB", "Prob"]
PLAIN = {
    "Sector_score": "Sector has a weak past audit record",
    "PARA_A": "Large discrepancy in planned spending (para A)",
    "PARA_B": "Large discrepancy in unplanned spending (para B)",
    "TOTAL": "Total discrepancy amount is high",
    "numbers": "Many past discrepancy cases",
    "Money_Value": "High amount of money involved in past misstatements",
    "District_Loss": "District has a history of losses",
    "History": "Firm's own history of loss cases",
}
FRAUD_ABOVE = 0.70


def main() -> dict:
    if not DATA.exists():
        raise SystemExit(f"Missing {DATA}. Download UCI Audit Data (id 475) and save audit_risk.csv there.")
    df = pd.read_csv(DATA)
    feats = [c for c in RAW if c in df.columns]
    X = df[feats].apply(pd.to_numeric, errors="coerce").fillna(0).to_numpy()
    y = df["Risk"].astype(int).to_numpy()

    # 5-fold cross-validation: with only 777 firms, one split would be too noisy.
    probs = np.zeros(len(y))
    for tr, te in StratifiedKFold(5, shuffle=True, random_state=42).split(X, y):
        m = xgb.XGBClassifier(n_estimators=150, max_depth=3, learning_rate=0.1,
                              eval_metric="logloss", random_state=42)
        m.fit(X[tr], y[tr])
        probs[te] = m.predict_proba(X[te])[:, 1]

    flagged = probs >= FRAUD_ABOVE
    model = xgb.XGBClassifier(n_estimators=150, max_depth=3, learning_rate=0.1,
                              eval_metric="logloss", random_state=42).fit(X, y)
    booster = model.get_booster()
    booster.feature_names = feats
    shap = booster.predict(xgb.DMatrix(X, feature_names=feats), pred_contribs=True)[:, :-1]
    importance = sorted(zip(feats, np.abs(shap).mean(0)), key=lambda t: -t[1])

    card = {
        "dataset": "UCI Audit Data (Hooda et al., 2018): 777 real Indian firms, Auditor Office of India, 2015-16",
        "purpose": "Real-data benchmark of the DHAAGA method; not GST returns",
        "features_used": feats,
        "dropped_as_leaky": [c for c in LEAKY if c in df.columns],
        "firms": int(len(y)),
        "positives": int(y.sum()),
        "cv_auc": round(float(roc_auc_score(y, probs)), 3),
        "precision_at_0.70": round(float(precision_score(y, flagged)), 3),
        "recall_at_0.70": round(float(recall_score(y, flagged)), 3),
        "wrongful_flags_per_100_honest_firms": round(100 * float(flagged[y == 0].mean()), 2),
        "top_reasons_overall": [{"feature": f, "reason": PLAIN.get(f, f), "mean_abs_shap": round(float(v), 3)}
                                for f, v in importance[:5]],
    }
    (ROOT / "ml" / "model_card_real.json").write_text(json.dumps(card, indent=2))
    return card


if __name__ == "__main__":
    print(json.dumps(main(), indent=2))
