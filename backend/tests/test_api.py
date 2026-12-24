from fastapi.testclient import TestClient

from app import auth
from app.main import app

client = TestClient(app)


def T(role, unit=None, uid=None):
    """A signed token without a database (unit endpoints read the token's claims)."""
    tok = auth.issue({"user_id": uid or f"{role}-x", "role": role, "unit_id": unit})
    return {"Authorization": f"Bearer {tok}"}


OFFICER = T("officer", uid="officer-1")


def test_health():
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["model_version"] == "v1"


def test_units_hide_labels():
    units = client.get("/units", headers=OFFICER).json()
    assert len(units) == 66
    assert all("archetype" not in u and "is_fraud" not in u for u in units)


def test_score_shell_has_reasons():
    s = client.get("/units/S-202/score", headers=OFFICER).json()
    assert s["track"] == "fraud_review" and len(s["reasons"]) == 3


def test_unknown_unit_404():
    assert client.get("/units/X-999/score", headers=OFFICER).status_code == 404


def test_real_benchmark_card():
    r = client.get("/model/card/real")
    assert r.status_code == 200
    assert r.json()["firms"] > 700
