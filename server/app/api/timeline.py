from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident
from app.database.session import get_db
from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.models.relationship import EvidenceRelationship
from app.models.user import User
from app.schemas import IncidentEventResponse

router = APIRouter(tags=["Timeline"])


@router.get("/incidents/{incident_id}/timeline", response_model=List[IncidentEventResponse])
def get_incident_timeline(
    incident_id: str,
    precision: str | None = Query(default=None, description="Filter by EXACT, APPROXIMATE, DATE_ONLY, MISSING, CONFLICTING"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    query = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id)
    if precision:
        query = query.filter(IncidentEvent.timestamp_precision == precision.upper())

    events = query.all()
    # Sort chronologically; missing timestamps appear at the end without invented dates
    events.sort(
        key=lambda e: (
            1 if e.normalized_timestamp is None else 0,
            e.normalized_timestamp.timestamp() if e.normalized_timestamp else float("inf"),
            e.created_at.timestamp(),
        )
    )

    ev_names = {
        f.id: f.original_filename
        for f in db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    }
    entities_by_ev: Dict[str, List[str]] = defaultdict(list)
    for ent in db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id).all():
        entities_by_ev[ent.evidence_id].append(ent.id)

    rels = db.query(EvidenceRelationship).filter(EvidenceRelationship.incident_id == incident_id).all()
    statuses_by_ev: Dict[str, List[str]] = defaultdict(list)
    for r in rels:
        for eid in r.supporting_evidence_ids:
            if r.review_status not in statuses_by_ev[eid]:
                statuses_by_ev[eid].append(r.review_status)

    return [
        IncidentEventResponse(
            id=evt.id,
            incident_id=evt.incident_id,
            evidence_id=evt.evidence_id,
            evidence_filename=ev_names.get(evt.evidence_id or "", None),
            title=evt.title,
            description=evt.description,
            event_type=evt.event_type,
            original_timestamp=evt.original_timestamp,
            normalized_timestamp=evt.normalized_timestamp,
            timezone_str=evt.timezone_str,
            timestamp_precision=evt.timestamp_precision,
            timestamp_confidence=evt.timestamp_confidence,
            timestamp_status=evt.timestamp_status,
            extraction_method=evt.extraction_method,
            conflict_group_id=evt.conflict_group_id,
            related_entity_ids=entities_by_ev.get(evt.evidence_id or "", []),
            relationship_statuses=statuses_by_ev.get(evt.evidence_id or "", []),
            created_at=evt.created_at,
        )
        for evt in events
    ]
