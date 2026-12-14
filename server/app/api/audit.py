from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident
from app.database.session import get_db
from app.models.audit import AuditLog
from app.models.user import User
from app.schemas import AuditLogResponse

router = APIRouter(tags=["Audit History"])


@router.get("/incidents/{incident_id}/audit", response_model=List[AuditLogResponse])
def get_incident_audit(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.incident_id == incident_id, AuditLog.user_id == current_user.id)
        .order_by(desc(AuditLog.timestamp))
        .all()
    )
    return [AuditLogResponse.model_validate(l) for l in logs]


@router.get("/audit/me", response_model=List[AuditLogResponse])
def get_my_audit_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    logs = (
        db.query(AuditLog)
        .filter(AuditLog.user_id == current_user.id)
        .order_by(desc(AuditLog.timestamp))
        .limit(200)
        .all()
    )
    return [AuditLogResponse.model_validate(l) for l in logs]
