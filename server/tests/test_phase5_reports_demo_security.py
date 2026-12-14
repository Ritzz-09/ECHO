from __future__ import annotations

import os
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_phase5.db"
os.environ["ECHO_STORAGE_DIR"] = "./test_storage_phase5"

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
    db_path = Path("test_phase5.db")
    if db_path.exists():
        db_path.unlink()
    storage = Path("test_storage_phase5")
    if storage.exists():
        shutil.rmtree(storage)


def test_full_demo_workflow_reports_audit_dashboard_and_security():
    with TestClient(app) as client:
        # User A registers & loads synthetic demo
        reg_a = client.post(
            "/api/auth/register",
            json={"email": "demo.a@example.com", "password": "Password123"},
        )
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        reg_b = client.post(
            "/api/auth/register",
            json={"email": "user.b@example.com", "password": "Password123"},
        )
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

        demo = client.post("/api/demo/load", headers=headers_a)
        assert demo.status_code == 201, demo.text
        inc_id = demo.json()["id"]
        assert demo.json()["evidence_count"] == 6
        assert demo.json()["title"] == "Online Banking Impersonation Fraud"

        # Dashboard summary reflects actual DB records
        dash = client.get("/api/dashboard/summary", headers=headers_a)
        assert dash.status_code == 200
        ddata = dash.json()
        assert ddata["total_incidents"] == 1
        assert ddata["total_evidence_files"] == 6
        assert ddata["processed_evidence"] == 6
        assert ddata["suggested_relationships_pending"] > 0
        assert ddata["unresolved_evidence_gaps"] > 0

        # Verify timeline has conflicting + missing timestamps from the 6 demo artifacts
        tl = client.get(f"/api/incidents/{inc_id}/timeline", headers=headers_a)
        assert tl.status_code == 200
        tl_items = tl.json()
        assert any(i["timestamp_status"] == "CONFLICTING" for i in tl_items)
        assert any(i["timestamp_status"] == "MISSING" for i in tl_items)

        # Generate PDF & JSON reports
        pdf_rep = client.post(
            f"/api/incidents/{inc_id}/reports",
            headers=headers_a,
            json={"report_type": "PDF"},
        )
        assert pdf_rep.status_code == 201, pdf_rep.text
        pdf_id = pdf_rep.json()["id"]

        json_rep = client.post(
            f"/api/incidents/{inc_id}/reports",
            headers=headers_a,
            json={"report_type": "JSON"},
        )
        assert json_rep.status_code == 201, json_rep.text
        json_id = json_rep.json()["id"]

        # Download PDF & JSON
        pdf_dl = client.get(f"/api/reports/{pdf_id}/download", headers=headers_a)
        assert pdf_dl.status_code == 200
        assert pdf_dl.content.startswith(b"%PDF-")

        json_dl = client.get(f"/api/reports/{json_id}/download", headers=headers_a)
        assert json_dl.status_code == 200
        parsed_json = json_dl.json()
        assert parsed_json["incident_overview"]["id"] == inc_id
        assert "NOT legally certified" in parsed_json["disclaimer"]
        assert len(parsed_json["evidence_inventory"]) == 6
        assert len(parsed_json["conflicting_timestamps"]) >= 2

        # User B cannot download User A's report or audit logs
        assert client.get(f"/api/reports/{pdf_id}/download", headers=headers_b).status_code == 403
        assert client.get(f"/api/incidents/{inc_id}/audit", headers=headers_b).status_code == 403

        # Audit log chain has hash links
        audit = client.get(f"/api/incidents/{inc_id}/audit", headers=headers_a)
        assert audit.status_code == 200
        logs = audit.json()
        assert len(logs) >= 6
        assert all(len(l["record_hash"]) == 64 for l in logs)

        # Reset demo works cleanly
        reset = client.post("/api/demo/reset", headers=headers_a)
        assert reset.status_code == 200
        assert reset.json()["evidence_count"] == 6
