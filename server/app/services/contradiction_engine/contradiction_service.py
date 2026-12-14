from __future__ import annotations

from collections import Counter
from typing import Dict, List

from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models.contradiction import Contradiction, ContradictionResolution
from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.models.relationship import EvidenceRelationship
from app.models.user import User
from app.services.audit_service import record_audit_event
from app.services.contradiction_engine.chronology_analyzer import (
    analyze_chronological_inconsistencies,
)
from app.services.contradiction_engine.duplicate_analyzer import analyze_duplicate_evidence
from app.services.contradiction_engine.entity_analyzer import analyze_entity_inconsistencies
from app.services.contradiction_engine.timestamp_analyzer import analyze_timestamp_contradictions
from app.services.contradiction_engine.transaction_analyzer import (
    analyze_transaction_inconsistencies,
)
from app.services.contradiction_engine.types import ContradictionCandidate
from app.services.contradiction_engine.url_analyzer import (
    analyze_url_and_domain_inconsistencies,
)


def detect_contradictions_for_incident(db: Session, incident_id: str) -> List[Contradiction]:
    """
    Run all 6 modular contradiction analyzers and synchronize with PostgreSQL/SQLAlchemy
    without erasing user resolution history or original extracted values.
    """
    files = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id).all()
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).all()
    relationships = (
        db.query(EvidenceRelationship)
        .filter(EvidenceRelationship.incident_id == incident_id)
        .all()
    )

    candidates: List[ContradictionCandidate] = []
    candidates.extend(analyze_timestamp_contradictions(files, entities, events))
    candidates.extend(analyze_entity_inconsistencies(files, entities, relationships))
    candidates.extend(analyze_transaction_inconsistencies(files, entities))
    candidates.extend(analyze_url_and_domain_inconsistencies(files, entities))
    candidates.extend(analyze_duplicate_evidence(files))
    candidates.extend(analyze_chronological_inconsistencies(files, entities, events))

    existing = {
        c.fingerprint: c
        for c in db.query(Contradiction).filter(Contradiction.incident_id == incident_id).all()
    }
    active_fps = set()

    for cand in candidates:
        active_fps.add(cand.fingerprint)
        if cand.fingerprint in existing:
            row = existing[cand.fingerprint]
            # Preserve user's resolution status & resolution history; refresh extracted explanation/values
            row.severity = cand.severity
            row.confidence = cand.confidence
            row.affected_evidence_ids = cand.affected_evidence_ids
            row.conflicting_values = cand.conflicting_values
            row.source_locations = cand.source_locations
            row.explanation = cand.explanation
            row.updated_at = utcnow()
        else:
            row = Contradiction(
                incident_id=incident_id,
                category=cand.category,
                severity=cand.severity,
                confidence=cand.confidence,
                fingerprint=cand.fingerprint,
                affected_evidence_ids=cand.affected_evidence_ids,
                conflicting_values=cand.conflicting_values,
                source_locations=cand.source_locations,
                explanation=cand.explanation,
                resolution_status="UNRESOLVED",
            )
            db.add(row)

    # Remove stale UNRESOLVED contradictions if underlying evidence was deleted/changed
    for fp, row in existing.items():
        if fp not in active_fps and row.resolution_status == "UNRESOLVED":
            db.delete(row)

    db.commit()
    return (
        db.query(Contradiction)
        .filter(Contradiction.incident_id == incident_id)
        .order_by(Contradiction.created_at.desc())
        .all()
    )


def resolve_contradiction(
    db: Session,
    contradiction: Contradiction,
    user: User,
    resolution_type: str,
    explanation: str,
) -> Contradiction:
    new_status = "UNRESOLVED" if resolution_type == "REOPENED" else resolution_type
    contradiction.resolution_status = new_status
    contradiction.updated_at = utcnow()

    res = ContradictionResolution(
        contradiction_id=contradiction.id,
        user_id=user.id,
        resolution_type=resolution_type,
        explanation=explanation.strip(),
    )
    db.add(res)
    db.flush()

    record_audit_event(
        db,
        user_id=user.id,
        incident_id=contradiction.incident_id,
        action="CONTRADICTION_RESOLVED",
        resource_type="CONTRADICTION",
        resource_id=contradiction.id,
        details={
            "category": contradiction.category,
            "severity": contradiction.severity,
            "resolution_type": resolution_type,
            "explanation": explanation.strip(),
        },
    )
    db.commit()
    db.refresh(contradiction)
    return contradiction


def summarize_contradictions(incident_id: str, contradictions: List[Contradiction]) -> dict:
    sev_counts = {"HIGH": 0, "MEDIUM": 0, "LOW": 0}
    cat_counts: Dict[str, int] = Counter()
    unresolved = 0
    resolved = 0

    for c in contradictions:
        sev_counts[c.severity] = sev_counts.get(c.severity, 0) + 1
        cat_counts[c.category] += 1
        if c.resolution_status == "UNRESOLVED":
            unresolved += 1
        else:
            resolved += 1

    # Order HIGH -> MEDIUM -> LOW, unresolved first
    sev_rank = {"HIGH": 0, "MEDIUM": 1, "LOW": 2}
    ordered = sorted(
        contradictions,
        key=lambda c: (0 if c.resolution_status == "UNRESOLVED" else 1, sev_rank.get(c.severity, 3)),
    )

    return {
        "incident_id": incident_id,
        "total": len(contradictions),
        "unresolved": unresolved,
        "resolved": resolved,
        "by_severity": sev_counts,
        "by_category": dict(cat_counts),
        "contradictions": ordered,
    }
