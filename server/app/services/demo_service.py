from __future__ import annotations

import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import ROOT_DIR
from app.database.base import utcnow
from app.models.evidence import EvidenceFile
from app.models.incident import Incident
from app.models.user import User
from app.services.audit_service import record_audit_event
from app.services.evidence.pipeline import process_evidence_file
from app.services.evidence.validator import validate_upload
from app.services.integrity.vault_service import store_encrypted_original

# Ensure scripts/ is importable
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.generate_demo_data import build_demo_evidence_files  # noqa: E402


DEMO_INCIDENT_TITLE = "Online Banking Impersonation Fraud"


def load_demo_incident_for_user(db: Session, user: User, reset_existing: bool = False) -> Incident:
    existing = (
        db.query(Incident)
        .filter(Incident.user_id == user.id, Incident.is_demo.is_(True))
        .first()
    )
    if existing and not reset_existing:
        return existing

    if existing and reset_existing:
        for ev in existing.evidence_files:
            try:
                p = Path(ev.storage_path)
                if p.exists():
                    p.unlink()
            except OSError:
                pass
        db.delete(existing)
        db.commit()

    incident = Incident(
        user_id=user.id,
        title=DEMO_INCIDENT_TITLE,
        category="Online financial fraud",
        description=(
            "[DEMO ONLY] Victim received an urgent WhatsApp KYC message impersonating Meridian Demo Bank, "
            "followed a suspicious URL, spoke with a fake support caller on +91 98201-44510, transferred "
            "INR 48,500.00 via UPI, and later noticed a conflicting timestamp on the debit alert email."
        ),
        incident_date="2026-11-18",
        notes="Synthetic demonstration scenario containing 6 multi-format artifacts, one timestamp conflict, and one missing timestamp.",
        is_demo=True,
    )
    db.add(incident)
    db.flush()

    record_audit_event(
        db,
        user_id=user.id,
        incident_id=incident.id,
        action="DEMO_INCIDENT_SEEDED",
        resource_type="INCIDENT",
        resource_id=incident.id,
        details={"title": incident.title},
    )
    db.commit()
    db.refresh(incident)

    artifacts = build_demo_evidence_files()
    for idx, (fname, mime, raw_bytes) in enumerate(artifacts):
        safe_name, fmt, canonical_mime = validate_upload(fname, mime, raw_bytes)
        sha256_hash, stored_filename, storage_path = store_encrypted_original(raw_bytes, fmt)
        ev = EvidenceFile(
            incident_id=incident.id,
            uploaded_by=user.id,
            original_filename=safe_name,
            stored_filename=stored_filename,
            mime_type=canonical_mime,
            file_format=fmt,
            file_size=len(raw_bytes),
            sha256_hash=sha256_hash,
            storage_path=storage_path,
            processing_status="UPLOADED",
            extraction_status="PENDING",
            integrity_status="RECORDED",
        )
        db.add(ev)
        incident.updated_at = utcnow()
        db.flush()

        record_audit_event(
            db,
            user_id=user.id,
            incident_id=incident.id,
            action="EVIDENCE_UPLOADED",
            resource_type="EVIDENCE_FILE",
            resource_id=ev.id,
            details={"filename": safe_name, "sha256_hash": sha256_hash, "demo": True},
        )
        db.commit()
        db.refresh(ev)

        # Run full intelligence hooks on the final artifact (and entity/text extraction on each)
        run_intel = idx == len(artifacts) - 1
        process_evidence_file(db, ev, actor_user_id=user.id, run_intelligence=run_intel)

    db.refresh(incident)
    return incident
