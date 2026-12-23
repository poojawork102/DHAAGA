"""
Tests that protect the demo story. Run:  cd backend && python -m pytest -q
If any of these fail after changing the data or model, the Round 2 demo breaks.
"""

import json
from pathlib import Path

import pytest

from app.features import FEATURES, compute_features
from app.model import score_unit

DATA = json.loads((Path(__file__).resolve().parents[1] / "data" / "cluster.json").read_text())
UNITS = {u["unit_id"]: u for u in DATA["units"]}
RETURNS: dict[str, list] = {}
for r in DATA["returns"]:
    RETURNS.setdefault(r["unit_id"], []).append(r)


def score(uid):
    return score_unit(UNITS[uid], RETURNS[uid])


def test_cluster_shape():
    assert len(DATA["units"]) == 66
    assert UNITS["A-112"]["looms"] == 24 and UNITS["A-112"]["karigars"] == 18


def test_features_complete():
    f = compute_features(UNITS["A-112"], RETURNS["A-112"])
    assert list(f) == FEATURES


def test_honest_unit_gets_nudge_not_fraud():
    assert score("A-112")["track"] == "friction"


@pytest.mark.parametrize("uid", ["S-201", "S-202", "S-203", "S-204", "S-205"])
def test_known_shells_go_to_officer(uid):
    assert score(uid)["track"] == "fraud_review"


def test_fraud_flag_always_has_reasons():
    assert len(score("S-202")["reasons"]) == 3


def test_novel_pattern_fools_model():
    # Failure autopsy depends on this: the model misses S-206, a human catches it.
    assert score("S-206")["track"] == "friction"


def test_no_honest_unit_in_fraud_band():
    honest = [u for u in DATA["units"] if not u["is_fraud"]]
    assert all(score(u["unit_id"])["track"] != "fraud_review" for u in honest)


def test_no_real_gstins():
    assert all(u["gstin"].startswith("27DEMO") for u in DATA["units"])
