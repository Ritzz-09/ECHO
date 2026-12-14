from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident
from app.database.session import get_db
from app.models.contradiction import Contradiction
from app.models.user import User
from app.schemas import (
    ContradictionResolutionRequest,
    ContradictionResponse,
    ContradictionSummaryResponse,
)
from app.services.contradiction_engine.contradiction_service import (
    detect_contradictions_for_incident,
    resolve_contradiction,
    summarize_contradictions,
)

router = APIRouter(tags=["Contradiction Engine"])


@router.get("/incidents/{incident_id}/contradictions", response_model=ContradictionSummaryResponse)
def list_contradictions(
    incident_id: str,
    category: Optional[str] = Query(default=None),
    severity: Optional[str] = Query(default=None),
    resolution_status: Optional[str] = Query(default=None),
    refresh: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    if refresh:
        rows = detect_contradictions_for_incident(db, incident_id)
    else:
        rows = db.query(Contradiction).filter(Contradiction.incident_id == incident_id).all()

    summary = summarize_contradictions(incident_id, rows)
    filtered = summary["contradictions"]
    if category and category != "ALL":
        filtered = [c for c in filtered if c.category == category]
    if severity and severity != "ALL":
        filtered = [c for c in filtered if c.severity == severity]
    if resolution_status and resolution_status != "ALL":
        filtered = [c for c in filtered if c.resolution_status == resolution_status]

    return ContradictionSummaryResponse(
        incident_id=summary["incident_id"],
        total=summary["total"],
        unresolved=summary["unresolved"],
        resolved=summary["resolved"],
        by_severity=summary["by_severity"],
        by_category=summary["by_category"],
        contradictions=[ContradictionResponse.model_validate(c) for c in filtered],
    )


@router.post(
    "/incidents/{incident_id}/contradictions/{contradiction_id}/resolve",
    response_model=ContradictionResponse,
)
def resolve_incident_contradiction(
    incident_id: str,
    contradiction_id: str,
    payload: ContradictionResolutionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    contradiction = (
        db.query(Contradiction)
        .filter(Contradiction.id == contradiction_id, Contradiction.incident_id == incident_id)
        .first()
    )
    if not contradiction:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Contradiction record not found for this incident.",
        )

    updated = resolve_contradiction(
        db=db,
        contradiction=contradiction,
        user=current_user,
        resolution_type=payload.resolution_type,
        explanation=payload.explanation,
    )
    return ContradictionResponse.model_validate(updated)
