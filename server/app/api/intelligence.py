from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident
from app.database.session import get_db
from app.models.relationship import EvidenceRelationship
from app.models.user import User
from app.schemas import IncidentSummaryResponse, IntelligenceAnalyzeResponse
from app.services.ai.summary_engine import generate_incident_summary
from app.services.audit_service import record_audit_event
from app.services.contradiction_engine.contradiction_service import (
    detect_contradictions_for_incident,
)
from app.services.gaps.gap_engine import analyze_gaps_for_incident, compute_gap_summary
from app.services.graph.graph_engine import rebuild_graph_for_incident
from app.services.timeline.timeline_engine import reconstruct_timeline_for_incident

router = APIRouter(tags=["Unified Intelligence"])


@router.post("/incidents/{incident_id}/intelligence/analyze", response_model=IntelligenceAnalyzeResponse)
def analyze_incident_intelligence(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)

    events = reconstruct_timeline_for_incident(db, incident_id)
    contradictions = detect_contradictions_for_incident(db, incident_id)
    rebuild_graph_for_incident(db, incident_id)
    gaps = analyze_gaps_for_incident(db, incident_id)
    gap_summary = compute_gap_summary(incident_id, gaps)

    rel_count = (
        db.query(EvidenceRelationship)
        .filter(EvidenceRelationship.incident_id == incident_id)
        .count()
    )

    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=incident_id,
        action="INTELLIGENCE_ANALYSIS_EXECUTED",
        resource_type="INCIDENT",
        resource_id=incident_id,
        details={
            "events": len(events),
            "relationships": rel_count,
            "contradictions": len(contradictions),
            "completeness_score": gap_summary["completeness_score"],
        },
    )
    db.commit()

    return IntelligenceAnalyzeResponse(
        incident_id=incident_id,
        events_count=len(events),
        relationships_count=rel_count,
        contradictions_count=len(contradictions),
        gaps_count=len(gaps),
        completeness_score=gap_summary["completeness_score"],
    )


@router.get("/incidents/{incident_id}/intelligence/summary", response_model=IncidentSummaryResponse)
def get_intelligence_summary(
    incident_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    return generate_incident_summary(db, incident_id)
