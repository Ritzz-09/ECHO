from __future__ import annotations

import os
import shutil
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_phase3.db"
os.environ["ECHO_STORAGE_DIR"] = "./test_storage_phase3"

from app.database.base import Base  # noqa: E402
from app.database.session import engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest.fixture(autouse=True)
def clean_env():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    db_path = Path("test_phase3.db")
    if db_path.exists():
        db_path.unlink()
    storage = Path("test_storage_phase3")
    if storage.exists():
        shutil.rmtree(storage)


def _sample_pdf() -> bytes:
    doc = pymupdf.open()
    p = doc.new_page()
    p.insert_text(
        (72, 72),
        "DEMO PAYMENT RECEIPT\nTransaction ID: TXN-MB-20261118-88421\nAmount: INR 48,500.00\nTimestamp: 2026-11-18 14:32:00 IST",
    )
    b = doc.tobytes()
    doc.close()
    return b


def test_graph_timeline_conflicts_gaps_and_summary():
    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            json={"email": "intel@example.com", "password": "Password123"},
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        inc = client.post(
            "/api/incidents",
            headers=headers,
            json={
                "title": "Online Banking Impersonation Fraud",
                "category": "Online financial fraud",
                "description": "Impersonator called and sent fake KYC link.",
                "incident_date": "2026-11-18",
            },
        )
        inc_id = inc.json()["id"]

        # Upload PDF receipt (14:32 IST)
        client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers,
            files={"file": ("receipt.pdf", _sample_pdf(), "application/pdf")},
        )

        # Upload EML alert with conflicting timestamp (15:18 +0530) for same TXN
        eml = (
            b"From: alerts@meridian-demo-bank.example\r\n"
            b"To: victim@example.com\r\n"
            b"Subject: [DEMO] Debit Alert TXN-MB-20261118-88421\r\n"
            b"Date: Wed, 18 Nov 2026 15:18:00 +0530\r\n\r\n"
            b"Debited INR 48,500.00 ref TXN-MB-20261118-88421.\r\n"
        )
        client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers,
            files={"file": ("alert.eml", eml, "message/rfc822")},
        )

        # Upload TXT with missing timestamp and shared partial ref 88421
        client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers,
            files={
                "file": (
                    "followup_sms.txt",
                    b"Caller +91 98201-44510 confirmed ref 88421 on https://secure-meridianbank-verify.example.com/kyc",
                    "text/plain",
                )
            },
        )

        # 1. Graph verification: AI_SUGGESTED / UNCERTAIN present, VERIFIED == 0 initially
        g = client.get(f"/api/incidents/{inc_id}/graph", headers=headers)
        assert g.status_code == 200
        gdata = g.json()
        assert gdata["stats"]["evidence_nodes"] == 3
        assert gdata["stats"]["verified"] == 0
        assert gdata["stats"]["ai_suggested"] > 0

        cross_edges = [
            e
            for e in gdata["edges"]
            if e["source_node_type"] == "EVIDENCE" and e["target_node_type"] == "EVIDENCE"
        ]
        assert any(e["relationship_type"] == "SAME_TRANSACTION" for e in cross_edges)
        assert any(e["review_status"] == "UNCERTAIN" for e in cross_edges)

        # Approve one edge -> becomes VERIFIED
        target_edge_id = cross_edges[0]["id"]
        rev = client.patch(
            f"/api/relationships/{target_edge_id}/review",
            headers=headers,
            json={"decision": "APPROVE"},
        )
        assert rev.status_code == 200
        assert rev.json()["review_status"] == "VERIFIED"

        # Create manual relationship -> USER_LINKED
        ev_nodes = [n["id"] for n in gdata["nodes"] if n["node_type"] == "EVIDENCE"]
        man = client.post(
            f"/api/incidents/{inc_id}/relationships",
            headers=headers,
            json={
                "source_node_type": "EVIDENCE",
                "source_node_id": ev_nodes[0],
                "target_node_type": "EVIDENCE",
                "target_node_id": ev_nodes[2],
                "relationship_type": "USER_LINKED",
                "explanation": "Victim confirmed SMS followed the payment receipt.",
                "supporting_evidence_ids": [ev_nodes[0], ev_nodes[2]],
            },
        )
        assert man.status_code == 201
        assert man.json()["review_status"] == "USER_LINKED"

        # 2. Timeline: check CONFLICTING and MISSING timestamps preserved explicitly
        tl = client.get(f"/api/incidents/{inc_id}/timeline", headers=headers)
        assert tl.status_code == 200
        events = tl.json()
        statuses = {e["timestamp_status"] for e in events}
        assert "CONFLICTING" in statuses
        assert "MISSING" in statuses

        # 3. Gaps: transaction_timestamp must be CONFLICTED, call_record MISSING, NOT_APPLICABLE works
        gaps = client.get(f"/api/incidents/{inc_id}/gaps", headers=headers)
        assert gaps.status_code == 200
        gap_data = gaps.json()
        by_key = {item["requirement_key"]: item for item in gap_data["gaps"]}
        assert by_key["transaction_timestamp"]["status"] == "CONFLICTED"
        assert by_key["call_record"]["status"] == "MISSING"

        upd_gap = client.post(
            f"/api/incidents/{inc_id}/gaps/{by_key['call_record']['id']}/status",
            headers=headers,
            json={"status": "NOT_APPLICABLE"},
        )
        assert upd_gap.status_code == 200
        assert upd_gap.json()["status"] == "NOT_APPLICABLE"

        # 4. Summary: strictly separated sections
        summ = client.get(f"/api/incidents/{inc_id}/summary", headers=headers)
        assert summ.status_code == 200
        sdata = summ.json()
        assert len(sdata["extracted_information"]) > 0
        assert len(sdata["user_provided_information"]) >= 2
        assert len(sdata["unresolved_information"]) > 0
        assert sdata["llm_used"] is False
