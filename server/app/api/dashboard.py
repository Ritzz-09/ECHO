from __future__ import annotations

from collections import Counter
from typing import Any, Dict, List

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.incidents import serialize_incident
from app.database.session import get_db
from app.models.contradiction import Contradiction
from app.models.evidence import EvidenceFile
from app.models.gap import EvidenceGap
from app.models.incident import Incident
from app.models.relationship import EvidenceRelationship
from app.models.user import User
from app.schemas import DashboardSummaryResponse

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])


@router.get("/summary", response_model=DashboardSummaryResponse)
def get_dashboard_summary(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incidents = (
        db.query(Incident)
        .filter(Incident.user_id == current_user.id)
        .order_by(desc(Incident.updated_at))
        .all()
    )
    inc_ids = [i.id for i in incidents]

    if not inc_ids:
        return DashboardSummaryResponse(
            total_incidents=0,
            total_evidence_files=0,
            processed_evidence=0,
            suggested_relationships_pending=0,
            integrity_warnings=0,
            unresolved_evidence_gaps=0,
            category_distribution=[],
            processing_status_distribution=[],
            relationship_status_distribution=[],
            activity_timeline=[],
            recent_incidents=[],
        )

    files = db.query(EvidenceFile).filter(EvidenceFile.incident_id.in_(inc_ids)).all()
    rels = db.query(EvidenceRelationship).filter(EvidenceRelationship.incident_id.in_(inc_ids)).all()
    gaps = db.query(EvidenceGap).filter(EvidenceGap.incident_id.in_(inc_ids)).all()
    contradictions = db.query(Contradiction).filter(Contradiction.incident_id.in_(inc_ids)).all()

    processed_count = sum(
        1 for f in files if f.processing_status in {"PROCESSED", "PARTIALLY_PROCESSED"}
    )
    pending_rels = sum(
        1 for r in rels if r.review_status in {"AI_SUGGESTED", "UNCERTAIN"}
    )
    integrity_warnings = sum(
        1 for f in files if f.integrity_status in {"MISMATCH", "UNAVAILABLE"}
    )
    unresolved_gaps = sum(
        1 for g in gaps if g.status in {"MISSING", "CONFLICTED", "UNVERIFIED", "NEEDS_REVIEW"}
    )
    unresolved_contradictions = sum(
        1 for c in contradictions if c.resolution_status == "UNRESOLVED"
    )
    high_severity_contradictions = sum(
        1 for c in contradictions if c.resolution_status == "UNRESOLVED" and c.severity == "HIGH"
    )

    cat_counts = Counter(i.category for i in incidents)
    proc_counts = Counter(f.processing_status for f in files)
    rel_counts = Counter(r.review_status for r in rels)

    # Activity timeline by date (incidents & evidence uploads)
    activity_map: Dict[str, Dict[str, int]] = {}
    for i in incidents:
        d = i.created_at.strftime("%Y-%m-%d")
        activity_map.setdefault(d, {"incidents": 0, "evidence": 0})["incidents"] += 1
    for f in files:
        d = f.upload_timestamp.strftime("%Y-%m-%d")
        activity_map.setdefault(d, {"incidents": 0, "evidence": 0})["evidence"] += 1

    activity_timeline: List[Dict[str, Any]] = [
        {"date": d, "incidents": vals["incidents"], "evidence": vals["evidence"]}
        for d, vals in sorted(activity_map.items())
    ]

    return DashboardSummaryResponse(
        total_incidents=len(incidents),
        total_evidence_files=len(files),
        processed_evidence=processed_count,
        suggested_relationships_pending=pending_rels,
        integrity_warnings=integrity_warnings,
        unresolved_evidence_gaps=unresolved_gaps,
        unresolved_contradictions=unresolved_contradictions,
        high_severity_contradictions=high_severity_contradictions,
        category_distribution=[{"name": k, "value": v} for k, v in cat_counts.items()],
        processing_status_distribution=[{"name": k, "value": v} for k, v in proc_counts.items()],
        relationship_status_distribution=[{"name": k, "value": v} for k, v in rel_counts.items()],
        activity_timeline=activity_timeline,
        recent_incidents=[serialize_incident(i, db) for i in incidents[:6]],
    )
