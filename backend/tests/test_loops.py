"""
Tests for Day 3: Prevent, Resolve, the human gates and the ledger (PRD FR-1 to FR-8, FR-13).
They need a Postgres database: set TEST_DATABASE_URL (CI starts one). Skipped otherwise.
Gemini is switched off here, so these test the deterministic path and the fallbacks.
"""

import os

import pytest

TEST_DB = os.environ.get("TEST_DATABASE_URL")
pytestmark = pytest.mark.skipif(not TEST_DB, reason="needs TEST_DATABASE_URL")


@pytest.fixture(scope="module")
def client():
    os.environ["DATABASE_URL"] = TEST_DB
    os.environ.pop("GEMINI_API_KEY", None)
    from fastapi.testclient import TestClient

    from app.db import seed
    from app.main import app
    seed(truncate=True)
    yield TestClient(app)
    os.environ.pop("DATABASE_URL", None)


_tokens = {}


def H(user):
    """Sign in once per demo user and send the JWT, as the website does."""
    if user not in _tokens:
        from fastapi.testclient import TestClient
        from app.main import app
        r = TestClient(app).post("/auth/login", json={"user_id": user, "password": "dhaaga@2026"})
        assert r.status_code == 200, r.text
        _tokens[user] = r.json()["token"]
    return {"Authorization": f"Bearer {_tokens[user]}"}


def test_prevent_finds_a112_mismatches(client):
    r = client.post("/prevent/check", json={"unit_id": "A-112"}, headers=H("owner-a112")).json()
    types = [i["type"] for i in r["issues"]]
    assert {"gstr1_3b_gap", "itc_excess_2b", "bill_not_in_2b", "itc04_due"} <= set(types)
    assert r["status"] == "waiting_owner"
    assert r["fix"]["extra_tax_to_pay"] == 10099 and r["fix"]["itc_deferred"] == 3810
    assert [s["task"] for s in r["steps"]] == ["T1", "T2", "T3", "T4"]
    assert "₹10,099" in r["message"]["hi"] and "₹10,099" in r["message"]["mr"]
    assert r["bill_source"] == "sample" and r["security"]["route"] == "local"


def test_owner_gate_is_enforced(client):
    case = client.post("/prevent/check", json={"unit_id": "A-112"}, headers=H("owner-a112")).json()["case_id"]
    assert client.post(f"/cases/{case}/decide", json={"decision": "approve"}).status_code == 401
    assert client.post(f"/cases/{case}/decide", json={"decision": "approve"}, headers=H("ca-1")).status_code == 403
    assert client.post(f"/cases/{case}/decide", json={"decision": "approve"},
                       headers=H("officer-1")).status_code == 403
    ok = client.post(f"/cases/{case}/decide", json={"decision": "approve"}, headers=H("owner-a112")).json()
    assert ok["status"] == "done" and ok["effect"]["gstr3b_tax"] == 34006
    again = client.post(f"/cases/{case}/decide", json={"decision": "approve"}, headers=H("owner-a112"))
    assert again.status_code == 409


def test_owner_cannot_approve_other_unit(client):
    case = client.post("/prevent/check", json={"unit_id": "A-103"}, headers=H("ca-1")).json()
    if case["status"] == "waiting_owner":
        r = client.post(f"/cases/{case['case_id']}/decide", json={"decision": "approve"}, headers=H("owner-a112"))
        assert r.status_code == 403


def test_resolve_notice_explained_and_ca_files(client):
    r = client.post("/resolve/notice", json={"unit_id": "A-112"}, headers=H("owner-a112")).json()
    assert r["kind"] == "itc04_penalty" and r["deadline"] == "2027-01-14"
    assert "14-01-2027" in r["explanation"]["hi"] and r["status"] == "waiting_ca"
    assert "CGST Act s.126" in r["cites"]
    case = r["case_id"]
    assert client.post(f"/cases/{case}/decide", json={"decision": "approve"},
                       headers=H("owner-a112")).status_code == 403
    assert client.patch(f"/cases/{case}/draft", json={"draft_reply": "edited"},
                        headers=H("owner-a112")).status_code == 403
    assert client.patch(f"/cases/{case}/draft", json={"draft_reply": "Edited by CA"},
                        headers=H("ca-1")).json()["edited"]
    filed = client.post(f"/cases/{case}/decide", json={"decision": "approve"}, headers=H("ca-1")).json()
    assert filed["status"] == "done" and filed["effect"]["filed"]
    detail = client.get(f"/cases/{case}", headers=H("ca-1")).json()
    assert detail["payload"]["draft_reply"] == "Edited by CA"
    acts = [e["action"] for e in detail["ledger"]]
    assert acts[:2] == ["ai:T5", "ai:T6"] and acts[-2:] == ["edit:T6", "approve:T6"]
    assert any(a.startswith("security:") for a in acts)


def test_ledger_chain_verifies_and_detects_tampering(client):
    assert client.get("/ledger/verify", headers=H("ca-1")).json()["ok"]
    from app.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("UPDATE ledger SET detail = '{\"summary\": \"tampered\"}' WHERE entry_id = 2")
    v = client.get("/ledger/verify", headers=H("ca-1")).json()
    assert not v["ok"] and v["broken_at"] == 2


def test_kpis_count_fixed_cases(client):
    k = client.get("/kpis").json()
    assert k["fixed_before_filing"] >= 1 and k["notices"] >= 1


def test_demo_reset(client):
    assert client.post("/demo/reset", headers=H("ca-1")).json()["seeded"]
    assert client.get("/ledger/verify", headers=H("ca-1")).json() == {"ok": True, "entries": 1, "broken_at": None}
    assert client.get("/cases", headers=H("ca-1")).json() == []


def test_login_rejects_bad_password(client):
    r = client.post("/auth/login", json={"user_id": "owner-a112", "password": "wrong"})
    assert r.status_code == 401


def test_bad_token_is_rejected(client):
    r = client.get("/auth/me", headers={"Authorization": "Bearer not-a-token"})
    assert r.status_code == 401


def test_owner_cannot_send_other_units_bill(client):
    r = client.post("/prevent/check", json={"unit_id": "A-101"}, headers=H("owner-a112"))
    assert r.status_code == 403


def test_owner_sees_only_own_cases(client):
    client.post("/prevent/check", json={"unit_id": "A-103"}, headers=H("ca-1"))
    mine = client.get("/cases", headers=H("owner-a112")).json()
    assert all(c["unit_id"] == "A-112" for c in mine)


def test_voice_agent_answers_from_case_facts(client):
    client.post("/prevent/check", json={"unit_id": "A-112"}, headers=H("owner-a112"))
    r = client.post("/assistant/ask", json={"question": "mera kya baaki hai?", "lang": "hi"},
                    headers=H("owner-a112")).json()
    assert r["source"] == "fallback" and "₹" in r["answer"]
    assert client.post("/assistant/ask", json={"question": "hi", "lang": "en"},
                       headers=H("ca-1")).status_code == 403
