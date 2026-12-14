from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, status
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident
from app.database.base import utcnow
from app.database.session import get_db
from app.models.evidence import EvidenceFile
from app.models.incident import Incident
from app.models.user import User
from app.schemas import (
    IncidentCreateRequest,
    IncidentResponse,
    IncidentUpdateRequest,
)
from app.services.audit_service import record_audit_event

router = APIRouter(prefix="/incidents", tags=["Incidents"])


def serialize_incident(incident: Incident, db: Session) -> IncidentResponse:
    files = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident.id).all()
    total = len(files)
    processed = sum(1 for f in files if f.processing_status in ("PROCESSED", "PARTIALLY_PROCESSED"))
    if total == 0:
        proc_status = "EMPTY"
    elif any(f.processing_status == "PROCESSING" for f in files):
        proc_status = "PROCESSING"
    elif processed == total:
        proc_status = "PROCESSED"
    elif any(f.processing_status == "FAILED" for f in files) and processed == 0:
        proc_status = "FAILED"
    elif processed > 0:
        proc_status = "PARTIALLY_PROCESSED"
    else:
        proc_status = "UPLOADED"

    return IncidentResponse(
        id=incident.id,
        user_id=incident.user_id,
        title=incident.title,
        category=incident.category,
        description=incident.description,
        incident_date=incident.incident_date,
        notes=incident.notes,
        is_demo=incident.is_demo,
        created_at=incident.created_at,
        updated_at=incident.updated_at,
        evidence_count=total,
        processed_count=processed,
        processing_status=proc_status,
    )


@router.post("", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
def create_incident(
    payload: IncidentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = Incident(
        user_id=current_user.id,
        title=payload.title.strip(),
        category=payload.category.strip(),
        description=payload.description.strip(),
        incident_date=payload.incident_date.strip() if payload.incident_date else None,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(incident)
    db.flush()

    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=incident.id,
        action="INCIDENT_CREATED",
        resource_type="INCIDENT",
        resource_id=incident.id,
        details={"title": incident.title, "category": incident.category},
    )
    db.commit()
    db.refresh(incident)
    return serialize_incident(incident, db)


@router.get("", response_model=List[IncidentResponse])
def list_incidents(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incidents = (
        db.query(Incident)
        .filter(Incident.user_id == current_user.id)
        .order_by(desc(Incident.updated_at))
        .all()
    )
    return [serialize_incident(inc, db) for inc in incidents]


@router.get("/{incident_id}", response_model=IncidentResponse)
def get_incident(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = get_owned_incident(incident_id, current_user, db)
    return serialize_incident(incident, db)


@router.put("/{incident_id}", response_model=IncidentResponse)
def update_incident(
    incident_id: str,
    payload: IncidentUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = get_owned_incident(incident_id, current_user, db)
    changes = {}
    if payload.title is not None:
        incident.title = payload.title.strip()
        changes["title"] = incident.title
    if payload.category is not None:
        incident.category = payload.category.strip()
        changes["category"] = incident.category
    if payload.description is not None:
        incident.description = payload.description.strip()
        changes["description_updated"] = True
    if payload.incident_date is not None:
        incident.incident_date = payload.incident_date.strip() or None
        changes["incident_date"] = incident.incident_date
    if payload.notes is not None:
        incident.notes = payload.notes.strip() or None
        changes["notes_updated"] = True

    incident.updated_at = utcnow()
    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=incident.id,
        action="INCIDENT_UPDATED",
        resource_type="INCIDENT",
        resource_id=incident.id,
        details=changes,
    )
    db.commit()
    db.refresh(incident)
    return serialize_incident(incident, db)


@router.delete("/{incident_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_incident(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = get_owned_incident(incident_id, current_user, db)
    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=None,
        action="INCIDENT_DELETED",
        resource_type="INCIDENT",
        resource_id=incident.id,
        details={"title": incident.title},
    )
    # Clean up stored encrypted evidence files safely
    from pathlib import Path

    for ev in incident.evidence_files:
        try:
            p = Path(ev.storage_path)
            if p.exists():
                p.unlink()
        except OSError:
            pass
    db.delete(incident)
    db.commit()
    return None
