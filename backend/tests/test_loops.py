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


def H(user):
    return {"X-User": user}


def test_prevent_finds_a112_mismatches(client):
    r = client.post("/prevent/check", json={"unit_id": "A-112"}).json()
    types = [i["type"] for i in r["issues"]]
    assert {"gstr1_3b_gap", "itc_excess_2b", "bill_not_in_2b", "itc04_due"} <= set(types)
    assert r["status"] == "waiting_owner"
    assert r["fix"]["extra_tax_to_pay"] == 10099 and r["fix"]["itc_deferred"] == 3810
    assert [s["task"] for s in r["steps"]] == ["T1", "T2", "T3", "T4"]
    assert "₹10,099" in r["message"]["hi"] and "₹10,099" in r["message"]["mr"]
    assert r["bill_source"] == "fallback"


def test_owner_gate_is_enforced(client):
    case = client.post("/prevent/check", json={"unit_id": "A-112"}).json()["case_id"]
    assert client.post(f"/cases/{case}/decide", json={"decision": "approve"}).status_code == 401
    assert client.post(f"/cases/{case}/decide", json={"decision": "approve"}, headers=H("ca-1")).status_code == 403
    assert client.post(f"/cases/{case}/decide", json={"decision": "approve"},
                       headers=H("officer-1")).status_code == 403
    ok = client.post(f"/cases/{case}/decide", json={"decision": "approve"}, headers=H("owner-a112")).json()
    assert ok["status"] == "done" and ok["effect"]["gstr3b_tax"] == 34006
    again = client.post(f"/cases/{case}/decide", json={"decision": "approve"}, headers=H("owner-a112"))
    assert again.status_code == 409


def test_owner_cannot_approve_other_unit(client):
    case = client.post("/prevent/check", json={"unit_id": "A-103"}).json()
    if case["status"] == "waiting_owner":
        r = client.post(f"/cases/{case['case_id']}/decide", json={"decision": "approve"}, headers=H("owner-a112"))
        assert r.status_code == 403


def test_resolve_notice_explained_and_ca_files(client):
    r = client.post("/resolve/notice", json={"unit_id": "A-112"}).json()
    assert r["kind"] == "itc04_penalty" and r["deadline"] == "2027-01-14"
    assert "2027-01-14" in r["explanation"]["hi"] and r["status"] == "waiting_ca"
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
    detail = client.get(f"/cases/{case}").json()
    assert detail["payload"]["draft_reply"] == "Edited by CA"
    assert [e["action"] for e in detail["ledger"]] == ["ai:T5", "ai:T6", "edit:T6", "approve:T6"]


def test_ledger_chain_verifies_and_detects_tampering(client):
    assert client.get("/ledger/verify").json()["ok"]
    from app.db import connect
    with connect() as conn, conn.cursor() as cur:
        cur.execute("UPDATE ledger SET detail = '{\"summary\": \"tampered\"}' WHERE entry_id = 2")
    v = client.get("/ledger/verify").json()
    assert not v["ok"] and v["broken_at"] == 2


def test_kpis_count_fixed_cases(client):
    k = client.get("/kpis").json()
    assert k["fixed_before_filing"] >= 1 and k["notices"] >= 1


def test_demo_reset(client):
    assert client.post("/demo/reset").json()["seeded"]
    assert client.get("/ledger/verify").json() == {"ok": True, "entries": 1, "broken_at": None}
    assert client.get("/cases").json() == []
