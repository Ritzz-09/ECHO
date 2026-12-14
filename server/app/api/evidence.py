from __future__ import annotations

from typing import List

from fastapi import APIRouter, BackgroundTasks, Depends, File, HTTPException, Query, UploadFile, status
from fastapi.responses import Response
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_evidence, get_owned_incident
from app.database.base import utcnow
from app.database.session import get_db
from app.models.entity import ExtractedEntity
from app.models.evidence import EvidenceFile
from app.models.integrity import IntegrityCheck
from app.models.user import User
from app.schemas import (
    EntityResponse,
    EvidenceResponse,
    IntegrityCheckResponse,
    TamperSimulationResponse,
)
from app.services.audit_service import record_audit_event
from app.services.evidence.pipeline import process_evidence_background, process_evidence_file
from app.services.evidence.validator import validate_upload
from app.services.integrity.vault_service import (
    decrypt_evidence_bytes,
    simulate_tamper_on_copy,
    store_encrypted_original,
    verify_evidence_integrity,
)

router = APIRouter(tags=["Evidence & Integrity"])


@router.post(
    "/incidents/{incident_id}/evidence",
    response_model=EvidenceResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_evidence(
    incident_id: str,
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    background: bool = Query(default=False, description="Process asynchronously in background"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = get_owned_incident(incident_id, current_user, db)
    raw_bytes = await file.read()

    safe_name, fmt, canonical_mime = validate_upload(
        filename=file.filename,
        content_type=file.content_type,
        raw_bytes=raw_bytes,
    )

    sha256_hash, stored_filename, storage_path, encrypted_blob = store_encrypted_original(raw_bytes, fmt)

    evidence = EvidenceFile(
        incident_id=incident.id,
        uploaded_by=current_user.id,
        original_filename=safe_name,
        stored_filename=stored_filename,
        mime_type=canonical_mime,
        file_format=fmt,
        file_size=len(raw_bytes),
        sha256_hash=sha256_hash,
        storage_path=storage_path,
        encrypted_payload=encrypted_blob,
        processing_status="UPLOADED",
        extraction_status="PENDING",
        integrity_status="RECORDED",
    )
    db.add(evidence)
    incident.updated_at = utcnow()
    db.flush()

    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=incident.id,
        action="EVIDENCE_UPLOADED",
        resource_type="EVIDENCE_FILE",
        resource_id=evidence.id,
        details={
            "filename": safe_name,
            "file_format": fmt,
            "file_size": len(raw_bytes),
            "sha256_hash": sha256_hash,
        },
    )
    db.commit()
    db.refresh(evidence)

    if background or len(raw_bytes) > 3 * 1024 * 1024:
        background_tasks.add_task(process_evidence_background, evidence.id, current_user.id)
    else:
        evidence = process_evidence_file(db, evidence, actor_user_id=current_user.id)

    return EvidenceResponse.model_validate(evidence)


@router.get("/incidents/{incident_id}/evidence", response_model=List[EvidenceResponse])
def list_incident_evidence(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.incident_id == incident_id)
        .order_by(desc(EvidenceFile.upload_timestamp))
        .all()
    )
    return [EvidenceResponse.model_validate(f) for f in files]


@router.get("/evidence/{evidence_id}", response_model=EvidenceResponse)
def get_evidence_detail(
    evidence_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evidence = get_owned_evidence(evidence_id, current_user, db)
    return EvidenceResponse.model_validate(evidence)


@router.get("/evidence/{evidence_id}/download")
def download_original_evidence(
    evidence_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evidence = get_owned_evidence(evidence_id, current_user, db)
    try:
        raw_bytes = decrypt_evidence_bytes(evidence)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Encrypted evidence file could not be retrieved from vault.",
        )

    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=evidence.incident_id,
        action="EVIDENCE_EXPORTED",
        resource_type="EVIDENCE_FILE",
        resource_id=evidence.id,
        details={"filename": evidence.original_filename},
    )
    db.commit()

    return Response(
        content=raw_bytes,
        media_type=evidence.mime_type,
        headers={
            "Content-Disposition": f'attachment; filename="{evidence.original_filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post("/evidence/{evidence_id}/process", response_model=EvidenceResponse)
def reprocess_evidence(
    evidence_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evidence = get_owned_evidence(evidence_id, current_user, db)
    updated = process_evidence_file(db, evidence, actor_user_id=current_user.id)
    return EvidenceResponse.model_validate(updated)


@router.post("/evidence/{evidence_id}/verify-integrity", response_model=IntegrityCheckResponse)
def verify_integrity(
    evidence_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evidence = get_owned_evidence(evidence_id, current_user, db)
    check = verify_evidence_integrity(db, evidence, current_user)
    return IntegrityCheckResponse(
        id=check.id,
        evidence_id=evidence.id,
        evidence_filename=evidence.original_filename,
        original_hash=check.original_hash,
        current_hash=check.current_hash,
        status=check.status,
        notes=check.notes,
        checked_at=check.checked_at,
    )


@router.get("/evidence/{evidence_id}/integrity-history", response_model=List[IntegrityCheckResponse])
def list_integrity_history(
    evidence_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evidence = get_owned_evidence(evidence_id, current_user, db)
    checks = (
        db.query(IntegrityCheck)
        .filter(IntegrityCheck.evidence_id == evidence.id)
        .order_by(desc(IntegrityCheck.checked_at))
        .all()
    )
    return [
        IntegrityCheckResponse(
            id=c.id,
            evidence_id=evidence.id,
            evidence_filename=evidence.original_filename,
            original_hash=c.original_hash,
            current_hash=c.current_hash,
            status=c.status,
            notes=c.notes,
            checked_at=c.checked_at,
        )
        for c in checks
    ]


@router.post("/evidence/{evidence_id}/simulate-tamper-copy", response_model=TamperSimulationResponse)
def simulate_tamper_copy(
    evidence_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    evidence = get_owned_evidence(evidence_id, current_user, db)
    result = simulate_tamper_on_copy(evidence)
    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=evidence.incident_id,
        action="INTEGRITY_TAMPER_DEMO_EXECUTED",
        resource_type="EVIDENCE_FILE",
        resource_id=evidence.id,
        details={
            "tampered_copy_hash": result["tampered_copy_hash"],
            "original_preserved": result["original_preserved"],
        },
    )
    db.commit()
    return TamperSimulationResponse(**result)


@router.get("/incidents/{incident_id}/entities", response_model=List[EntityResponse])
def list_incident_entities(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    rows = (
        db.query(ExtractedEntity, EvidenceFile.original_filename)
        .join(EvidenceFile, ExtractedEntity.evidence_id == EvidenceFile.id)
        .filter(ExtractedEntity.incident_id == incident_id)
        .order_by(ExtractedEntity.entity_type, ExtractedEntity.created_at)
        .all()
    )
    return [
        EntityResponse(
            id=ent.id,
            incident_id=ent.incident_id,
            evidence_id=ent.evidence_id,
            entity_type=ent.entity_type,
            raw_value=ent.raw_value,
            normalized_value=ent.normalized_value,
            confidence=ent.confidence,
            extraction_method=ent.extraction_method,
            source_location=ent.source_location,
            needs_review=ent.needs_review,
            created_at=ent.created_at,
            evidence_filename=fname,
        )
        for ent, fname in rows
    ]
