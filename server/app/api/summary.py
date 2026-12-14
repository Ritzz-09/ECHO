from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident
from app.database.session import get_db
from app.models.user import User
from app.schemas import IncidentSummaryResponse
from app.services.ai.summary_engine import generate_incident_summary

router = APIRouter(tags=["AI-Assisted Summary"])


@router.get("/incidents/{incident_id}/summary", response_model=IncidentSummaryResponse)
def get_incident_summary(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    return generate_incident_summary(db, incident_id)
