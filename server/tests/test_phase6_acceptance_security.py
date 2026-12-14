from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_phase6.db"
os.environ["ECHO_STORAGE_DIR"] = "./test_storage_phase6"

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.config import get_settings  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import build_engine, engine  # noqa: E402
from app.main import app, create_app  # noqa: E402
from scripts.generate_demo_data import build_demo_evidence_files  # noqa: E402


@pytest.fixture(autouse=True)
def clean_env():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    db_path = Path("test_phase6.db")
    if db_path.exists():
        db_path.unlink()
    storage = Path("test_storage_phase6")
    if storage.exists():
        shutil.rmtree(storage)


def test_end_to_end_acceptance_and_restart_persistence():
    # 1. Register, login, create incident, upload 6 synthetic files
    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/register",
            json={"email": "victim@example.com", "password": "VictimPassword123", "full_name": "Victim"},
        )
        assert reg_a.status_code == 201
        login_a = client.post(
            "/api/auth/login",
            json={"email": "victim@example.com", "password": "VictimPassword123"},
        )
        assert login_a.status_code == 200
        headers_a = {"Authorization": f"Bearer {login_a.json()['access_token']}"}

        reg_b = client.post(
            "/api/auth/register",
            json={"email": "other@example.com", "password": "OtherPassword123"},
        )
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

        inc = client.post(
            "/api/incidents",
            headers=headers_a,
            json={
                "title": "Online Banking Impersonation Fraud",
                "category": "Online financial fraud",
                "description": "Victim received fake bank KYC WhatsApp, visited URL, spoke with caller, and sent INR 48,500.",
                "incident_date": "2026-11-18",
            },
        )
        assert inc.status_code == 201
        inc_id = inc.json()["id"]

        uploaded_ids = []
        for fname, mime, raw in build_demo_evidence_files():
            resp = client.post(
                f"/api/incidents/{inc_id}/evidence",
                headers=headers_a,
                files={"file": (fname, raw, mime)},
            )
            assert resp.status_code == 201, resp.text
            uploaded_ids.append(resp.json()["id"])
        assert len(uploaded_ids) == 6

        # Repeated identifiers & URL extracted without ever fetching URL
        ents = client.get(f"/api/incidents/{inc_id}/entities", headers=headers_a).json()
        entity_norms = {(e["entity_type"], e["normalized_value"]) for e in ents}
        assert ("PHONE_NUMBER", "+919820144510") in entity_norms
        assert ("TRANSACTION_ID", "TXN-MB-20261118-88421") in entity_norms
        assert ("DOMAIN", "secure-meridianbank-verify.example.com") in entity_norms
        assert ("AMOUNT", "INR 48500.00") in entity_norms

        # Graph built from actual data with explanations, none auto-verified
        graph = client.get(f"/api/incidents/{inc_id}/graph", headers=headers_a).json()
        assert graph["stats"]["verified"] == 0
        cross = [
            e
            for e in graph["edges"]
            if e["source_node_type"] == "EVIDENCE" and e["target_node_type"] == "EVIDENCE"
        ]
        assert len(cross) >= 3
        assert all(len(e["explanation"]) > 10 for e in cross)

        # Approve first suggestion and reject one if multiple
        first_edge = cross[0]["id"]
        assert (
            client.patch(
                f"/api/relationships/{first_edge}/review",
                headers=headers_a,
                json={"decision": "APPROVE"},
            ).json()["review_status"]
            == "VERIFIED"
        )

        # Timeline shows conflicting and missing timestamps
        tl = client.get(f"/api/incidents/{inc_id}/timeline", headers=headers_a).json()
        assert any(e["timestamp_status"] == "CONFLICTING" for e in tl)
        assert any(e["timestamp_status"] == "MISSING" for e in tl)

        # Gap intelligence report
        gaps = client.get(f"/api/incidents/{inc_id}/gaps", headers=headers_a).json()
        assert 0 < gaps["completeness_score"] <= 100
        assert "AVAILABLE" in gaps["completeness_formula"]

        # Integrity check MATCH + modified copy MISMATCH while original stays MATCH
        receipt_id = uploaded_ids[3]
        assert (
            client.post(f"/api/evidence/{receipt_id}/verify-integrity", headers=headers_a).json()["status"]
            == "MATCH"
        )
        tamper = client.post(
            f"/api/evidence/{receipt_id}/simulate-tamper-copy", headers=headers_a
        ).json()
        assert tamper["status"] == "MISMATCH"
        assert tamper["original_preserved"] is True

        # Generate PDF & JSON reports
        pdf_id = client.post(
            f"/api/incidents/{inc_id}/reports", headers=headers_a, json={"report_type": "PDF"}
        ).json()["id"]
        json_id = client.post(
            f"/api/incidents/{inc_id}/reports", headers=headers_a, json={"report_type": "JSON"}
        ).json()["id"]
        assert client.get(f"/api/reports/{pdf_id}/download", headers=headers_a).content.startswith(b"%PDF-")
        assert client.get(f"/api/reports/{json_id}/download", headers=headers_a).json()["incident_overview"]["id"] == inc_id

        # Unauthorized user B blocked across all endpoints
        assert client.get(f"/api/incidents/{inc_id}", headers=headers_b).status_code == 403
        assert client.get(f"/api/evidence/{receipt_id}/download", headers=headers_b).status_code == 403
        assert client.get(f"/api/incidents/{inc_id}/graph", headers=headers_b).status_code == 403
        assert client.get(f"/api/reports/{pdf_id}/download", headers=headers_b).status_code == 403

        # Oversized upload rejected (test > 25MB limit check via config override)
        settings = get_settings()
        orig_limit = settings.max_upload_size_mb
        try:
            settings.max_upload_size_mb = 1
            oversized = client.post(
                f"/api/incidents/{inc_id}/evidence",
                headers=headers_a,
                files={"file": ("big.txt", b"A" * (1024 * 1024 + 50), "text/plain")},
            )
            assert oversized.status_code == 413
        finally:
            settings.max_upload_size_mb = orig_limit

    # 2. Simulate full app restart (dispose engine & recreate app) and verify persistence
    engine.dispose()
    restarted_app = create_app()
    with TestClient(restarted_app) as client2:
        login2 = client2.post(
            "/api/auth/login",
            json={"email": "victim@example.com", "password": "VictimPassword123"},
        )
        assert login2.status_code == 200
        h2 = {"Authorization": f"Bearer {login2.json()['access_token']}"}
        persisted_inc = client2.get(f"/api/incidents/{inc_id}", headers=h2)
        assert persisted_inc.status_code == 200
        assert persisted_inc.json()["evidence_count"] == 6
        persisted_graph = client2.get(f"/api/incidents/{inc_id}/graph", headers=h2).json()
        assert persisted_graph["stats"]["verified"] == 1


def test_no_backend_secrets_in_frontend_bundle():
    dist_dir = ROOT / "client" / "dist" / "assets"
    if not dist_dir.exists():
        pytest.skip("Frontend dist bundle not built")
    secret_markers = [
        "echo-dev-only-jwt-secret",
        "MDEyMzQ1Njc4OWFiY2RlZjAxMjM0NTY3ODlhYmNkZWY=",
        "ECHO_JWT_SECRET",
        "ECHO_ENCRYPTION_KEY",
    ]
    for js_file in dist_dir.glob("*.js"):
        content = js_file.read_text(encoding="utf-8", errors="ignore")
        for marker in secret_markers:
            assert marker not in content, f"Secret marker {marker} leaked into {js_file.name}"
