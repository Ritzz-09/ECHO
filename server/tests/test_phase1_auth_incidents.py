from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ["DATABASE_URL"] = "sqlite:///./test_phase1.db"
os.environ["ECHO_STORAGE_DIR"] = "./test_storage_phase1"

from app.main import app  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import engine  # noqa: E402


@pytest.fixture(autouse=True)
def clean_db():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    db_path = Path("test_phase1.db")
    if db_path.exists():
        db_path.unlink()


def test_health_and_auth_and_incident_crud():
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["status"] == "ok"

        # Register User A
        reg = client.post(
            "/api/auth/register",
            json={
                "email": "victim.a@example.com",
                "password": "StrongPassword123",
                "full_name": "Victim A",
            },
        )
        assert reg.status_code == 201, reg.text
        token_a = reg.json()["access_token"]
        headers_a = {"Authorization": f"Bearer {token_a}"}

        # Duplicate registration blocked
        dup = client.post(
            "/api/auth/register",
            json={
                "email": "victim.a@example.com",
                "password": "StrongPassword123",
            },
        )
        assert dup.status_code == 409

        # Login User A
        login = client.post(
            "/api/auth/login",
            json={"email": "victim.a@example.com", "password": "StrongPassword123"},
        )
        assert login.status_code == 200

        # Me endpoint
        me = client.get("/api/auth/me", headers=headers_a)
        assert me.status_code == 200
        assert me.json()["email"] == "victim.a@example.com"

        # Create Incident
        inc = client.post(
            "/api/incidents",
            headers=headers_a,
            json={
                "title": "Online Banking Impersonation Fraud",
                "category": "Online financial fraud",
                "description": "Received fake bank KYC message and transferred funds.",
                "incident_date": "2026-11-18",
            },
        )
        assert inc.status_code == 201, inc.text
        inc_id = inc.json()["id"]

        # Register User B and verify User B cannot access User A's incident
        reg_b = client.post(
            "/api/auth/register",
            json={"email": "user.b@example.com", "password": "StrongPassword123"},
        )
        assert reg_b.status_code == 201
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

        forbidden = client.get(f"/api/incidents/{inc_id}", headers=headers_b)
        assert forbidden.status_code == 403

        # Update Incident as User A
        upd = client.put(
            f"/api/incidents/{inc_id}",
            headers=headers_a,
            json={"notes": "Reported to local bank helpline."},
        )
        assert upd.status_code == 200
        assert upd.json()["notes"] == "Reported to local bank helpline."

        # Delete Incident as User A
        dele = client.delete(f"/api/incidents/{inc_id}", headers=headers_a)
        assert dele.status_code == 204


def test_isolated_jury_demo_sessions():
    with TestClient(app) as client:
        s1 = client.post("/api/auth/demo-session")
        s2 = client.post("/api/auth/demo-session")
        assert s1.status_code == 201
        assert s2.status_code == 201
        u1 = s1.json()["user"]
        u2 = s2.json()["user"]
        assert u1["id"] != u2["id"]
        assert u1["email"] != u2["email"]

        h1 = {"Authorization": f"Bearer {s1.json()['access_token']}"}
        h2 = {"Authorization": f"Bearer {s2.json()['access_token']}"}
        inc1 = client.post(
            "/api/incidents",
            headers=h1,
            json={"title": "Jury One Sandbox", "category": "Phishing", "description": "Isolated test"},
        )
        assert inc1.status_code == 201
        assert client.get(f"/api/incidents/{inc1.json()['id']}", headers=h2).status_code == 403
