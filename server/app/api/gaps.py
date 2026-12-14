from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident
from app.database.base import utcnow
from app.database.session import get_db
from app.models.gap import EvidenceGap
from app.models.user import User
from app.schemas import (
    EvidenceGapResponse,
    GapAnalysisSummaryResponse,
    GapStatusUpdateRequest,
)
from app.services.audit_service import record_audit_event
from app.services.gaps.gap_engine import analyze_gaps_for_incident, compute_gap_summary

router = APIRouter(tags=["Evidence Gap Intelligence"])


@router.get("/incidents/{incident_id}/gaps", response_model=GapAnalysisSummaryResponse)
def get_incident_gaps(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    gaps = db.query(EvidenceGap).filter(EvidenceGap.incident_id == incident_id).all()
    if not gaps:
        gaps = analyze_gaps_for_incident(db, incident_id)
    summary = compute_gap_summary(incident_id, gaps)
    return GapAnalysisSummaryResponse(
        incident_id=summary["incident_id"],
        profile_name=summary["profile_name"],
        completeness_score=summary["completeness_score"],
        completeness_formula=summary["completeness_formula"],
        counts=summary["counts"],
        gaps=[EvidenceGapResponse.model_validate(g) for g in summary["gaps"]],
    )


@router.post("/incidents/{incident_id}/analyze-gaps", response_model=GapAnalysisSummaryResponse)
def run_gap_analysis(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    gaps = analyze_gaps_for_incident(db, incident_id)
    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=incident_id,
        action="GAP_ANALYSIS_EXECUTED",
        resource_type="INCIDENT",
        resource_id=incident_id,
        details={"requirement_count": len(gaps)},
    )
    db.commit()
    summary = compute_gap_summary(incident_id, gaps)
    return GapAnalysisSummaryResponse(
        incident_id=summary["incident_id"],
        profile_name=summary["profile_name"],
        completeness_score=summary["completeness_score"],
        completeness_formula=summary["completeness_formula"],
        counts=summary["counts"],
        gaps=[EvidenceGapResponse.model_validate(g) for g in summary["gaps"]],
    )


@router.post("/incidents/{incident_id}/gaps/{gap_id}/status", response_model=EvidenceGapResponse)
def update_gap_status(
    incident_id: str,
    gap_id: str,
    payload: GapStatusUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    gap = (
        db.query(EvidenceGap)
        .filter(EvidenceGap.id == gap_id, EvidenceGap.incident_id == incident_id)
        .first()
    )
    if not gap:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Evidence gap requirement not found.")

    old_status = gap.status
    gap.status = payload.status
    gap.updated_at = utcnow()
    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=incident_id,
        action="GAP_STATUS_UPDATED",
        resource_type="EVIDENCE_GAP",
        resource_id=gap.id,
        details={"requirement_key": gap.requirement_key, "old_status": old_status, "new_status": payload.status},
    )
    db.commit()
    db.refresh(gap)
    return EvidenceGapResponse.model_validate(gap)
