from __future__ import annotations

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.incidents import serialize_incident
from app.database.session import get_db
from app.models.user import User
from app.schemas import IncidentResponse
from app.services.demo_service import load_demo_incident_for_user

router = APIRouter(prefix="/demo", tags=["Demonstration Scenario"])


@router.post("/load", response_model=IncidentResponse, status_code=status.HTTP_201_CREATED)
def load_demo(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = load_demo_incident_for_user(db, current_user, reset_existing=False)
    return serialize_incident(incident, db)


@router.post("/reset", response_model=IncidentResponse)
def reset_demo(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = load_demo_incident_for_user(db, current_user, reset_existing=True)
    return serialize_incident(incident, db)
