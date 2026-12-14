from __future__ import annotations

import io
import os
import shutil
from pathlib import Path

import pymupdf
import pytest
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

os.environ["DATABASE_URL"] = "sqlite:///./test_phase2.db"
os.environ["ECHO_STORAGE_DIR"] = "./test_storage_phase2"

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
    db_path = Path("test_phase2.db")
    if db_path.exists():
        db_path.unlink()
    storage = Path("test_storage_phase2")
    if storage.exists():
        shutil.rmtree(storage)


def _create_sample_png() -> bytes:
    img = Image.new("RGB", (900, 300), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text(
        (20, 40),
        "DEMO WhatsApp Alert\nCall +91 98201-44510 immediately\nVisit https://secure-meridianbank-verify.example.com/kyc\nTime: 2026-11-18 14:12 IST",
        fill=(0, 0, 0),
    )
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _create_sample_pdf() -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text(
        (72, 72),
        "DEMO PAYMENT RECEIPT\nTransaction ID: TXN-MB-20261118-88421\nAmount: INR 48,500.00\nUPI: demo.escrow99@exampleupi\nTimestamp: 2026-11-18 14:32:00 IST",
        fontsize=12,
    )
    data = doc.tobytes()
    doc.close()
    return data


def test_evidence_validation_and_security():
    with TestClient(app) as client:
        reg_a = client.post(
            "/api/auth/register",
            json={"email": "a@example.com", "password": "Password123"},
        )
        headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

        reg_b = client.post(
            "/api/auth/register",
            json={"email": "b@example.com", "password": "Password123"},
        )
        headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

        inc = client.post(
            "/api/incidents",
            headers=headers_a,
            json={
                "title": "Security Test Incident",
                "category": "Phishing",
                "description": "Testing upload validation.",
            },
        )
        inc_id = inc.json()["id"]

        # Unsupported extension
        bad_ext = client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers_a,
            files={"file": ("malware.exe", b"MZ\x90\x00", "application/octet-stream")},
        )
        assert bad_ext.status_code == 415

        # Spoofed PNG magic bytes
        spoofed_png = client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers_a,
            files={"file": ("fake.png", b"NOT_A_PNG_FILE", "image/png")},
        )
        assert spoofed_png.status_code == 400

        # Path traversal filename
        traversal = client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers_a,
            files={"file": ("../../etc/passwd.txt", b"hello world", "text/plain")},
        )
        assert traversal.status_code == 400

        # Valid TXT upload
        ok_txt = client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers_a,
            files={"file": ("notes.txt", b"URL: https://phish.example.com/login", "text/plain")},
        )
        assert ok_txt.status_code == 201
        ev_id = ok_txt.json()["id"]

        # User B cannot access or download User A's evidence
        assert client.get(f"/api/evidence/{ev_id}", headers=headers_b).status_code == 403
        assert client.get(f"/api/evidence/{ev_id}/download", headers=headers_b).status_code == 403


def test_processors_ocr_entities_and_integrity():
    with TestClient(app) as client:
        reg = client.post(
            "/api/auth/register",
            json={"email": "forensics@example.com", "password": "Password123"},
        )
        headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
        inc = client.post(
            "/api/incidents",
            headers=headers,
            json={
                "title": "Online Banking Impersonation Fraud",
                "category": "Online financial fraud",
                "description": "Multi-channel fraud artifacts.",
            },
        )
        inc_id = inc.json()["id"]

        # 1. PNG OCR
        png_bytes = _create_sample_png()
        up_png = client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers,
            files={"file": ("whatsapp.png", png_bytes, "image/png")},
        )
        assert up_png.status_code == 201, up_png.text
        png_data = up_png.json()
        assert png_data["processing_status"] in ("PROCESSED", "PARTIALLY_PROCESSED")
        assert len(png_data["sha256_hash"]) == 64

        # 2. PDF
        pdf_bytes = _create_sample_pdf()
        up_pdf = client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers,
            files={"file": ("receipt.pdf", pdf_bytes, "application/pdf")},
        )
        assert up_pdf.status_code == 201, up_pdf.text
        pdf_id = up_pdf.json()["id"]
        assert up_pdf.json()["processing_status"] == "PROCESSED"

        # 3. EML
        eml_bytes = (
            b"From: alerts@meridian-demo-bank.example\r\n"
            b"To: victim@example.com\r\n"
            b"Subject: [DEMO] Debit Alert TXN-MB-20261118-88421\r\n"
            b"Date: Wed, 18 Nov 2026 15:18:00 +0530\r\n\r\n"
            b"Amount INR 48,500.00 debited for TXN-MB-20261118-88421.\r\n"
        )
        up_eml = client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers,
            files={"file": ("alert.eml", eml_bytes, "message/rfc822")},
        )
        assert up_eml.status_code == 201

        # 4. CSV
        csv_bytes = (
            b"caller_number,timestamp,duration_sec,label\n"
            b"+919820144510,2026-11-18 14:25:00 IST,412,DEMO Support\n"
        )
        up_csv = client.post(
            f"/api/incidents/{inc_id}/evidence",
            headers=headers,
            files={"file": ("calls.csv", csv_bytes, "text/csv")},
        )
        assert up_csv.status_code == 201

        # Check extracted entities
        ents = client.get(f"/api/incidents/{inc_id}/entities", headers=headers)
        assert ents.status_code == 200
        ent_list = ents.json()
        types = {e["entity_type"] for e in ent_list}
        norms = {e["normalized_value"] for e in ent_list}
        assert "TRANSACTION_ID" in types
        assert "TXN-MB-20261118-88421" in norms
        assert "PHONE_NUMBER" in types
        assert "+919820144510" in norms
        assert "AMOUNT" in types
        assert "INR 48500.00" in norms

        # Integrity check MATCH
        ver = client.post(f"/api/evidence/{pdf_id}/verify-integrity", headers=headers)
        assert ver.status_code == 200
        assert ver.json()["status"] == "MATCH"

        # Tamper copy simulation shows MISMATCH without modifying original
        tamper = client.post(f"/api/evidence/{pdf_id}/simulate-tamper-copy", headers=headers)
        assert tamper.status_code == 200
        assert tamper.json()["status"] == "MISMATCH"
        assert tamper.json()["original_preserved"] is True

        # Download original returns exact bytes
        dl = client.get(f"/api/evidence/{pdf_id}/download", headers=headers)
        assert dl.status_code == 200
        assert dl.content == pdf_bytes
