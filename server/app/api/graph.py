from __future__ import annotations

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_owned_incident, get_owned_relationship
from app.database.base import utcnow
from app.database.session import get_db
from app.models.relationship import EvidenceRelationship
from app.models.user import User
from app.schemas import (
    GraphNode,
    GraphResponse,
    RelationshipCreateRequest,
    RelationshipResponse,
    RelationshipReviewRequest,
)
from app.services.audit_service import record_audit_event
from app.services.gaps.gap_engine import analyze_gaps_for_incident
from app.services.graph.graph_engine import build_networkx_graph, rebuild_graph_for_incident

router = APIRouter(tags=["Evidence Continuity Graph"])


def _serialize_graph(db: Session, incident_id: str) -> GraphResponse:
    nx_graph = build_networkx_graph(db, incident_id)
    nodes: List[GraphNode] = []
    for node_id, attrs in nx_graph.nodes(data=True):
        nodes.append(
            GraphNode(
                id=str(node_id),
                node_type=attrs.get("node_type", "ENTITY"),
                label=attrs.get("label", str(node_id)),
                sub_type=attrs.get("sub_type", ""),
                data={k: v for k, v in attrs.items() if k not in {"node_type", "label", "sub_type"}},
            )
        )

    rels = (
        db.query(EvidenceRelationship)
        .filter(EvidenceRelationship.incident_id == incident_id)
        .order_by(EvidenceRelationship.created_at)
        .all()
    )
    edges = [RelationshipResponse.model_validate(r) for r in rels]

    stats = {
        "total_nodes": len(nodes),
        "evidence_nodes": sum(1 for n in nodes if n.node_type == "EVIDENCE"),
        "entity_nodes": sum(1 for n in nodes if n.node_type == "ENTITY"),
        "event_nodes": sum(1 for n in nodes if n.node_type == "EVENT"),
        "total_edges": len(edges),
        "verified": sum(1 for e in edges if e.review_status == "VERIFIED"),
        "user_linked": sum(1 for e in edges if e.review_status == "USER_LINKED"),
        "ai_suggested": sum(1 for e in edges if e.review_status == "AI_SUGGESTED"),
        "uncertain": sum(1 for e in edges if e.review_status == "UNCERTAIN"),
        "conflicting": sum(1 for e in edges if e.review_status == "CONFLICTING"),
        "rejected": sum(1 for e in edges if e.review_status == "REJECTED"),
    }
    return GraphResponse(incident_id=incident_id, nodes=nodes, edges=edges, stats=stats)


def _apply_review_decision(
    rel: EvidenceRelationship,
    decision: str,
    current_user: User,
    db: Session,
) -> RelationshipResponse:
    if decision == "UNDO":
        restored = rel.previous_review_status or "AI_SUGGESTED"
        rel.previous_review_status = rel.review_status
        rel.review_status = restored
        rel.reviewed_at = None if restored in {"AI_SUGGESTED", "UNCERTAIN"} else utcnow()
        audit_action = "RELATIONSHIP_REVIEW_UNDONE"
    else:
        decision_map = {
            "APPROVE": ("VERIFIED", "RELATIONSHIP_APPROVED"),
            "REJECT": ("REJECTED", "RELATIONSHIP_REJECTED"),
            "UNCERTAIN": ("UNCERTAIN", "RELATIONSHIP_MARKED_UNCERTAIN"),
            "CONFLICTING": ("CONFLICTING", "RELATIONSHIP_MARKED_CONFLICTING"),
        }
        new_status, audit_action = decision_map[decision]
        rel.previous_review_status = rel.review_status
        rel.review_status = new_status
        rel.reviewed_at = utcnow()

    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=rel.incident_id,
        action=audit_action,
        resource_type="EVIDENCE_RELATIONSHIP",
        resource_id=rel.id,
        details={
            "decision": decision,
            "previous_status": rel.previous_review_status,
            "new_status": rel.review_status,
        },
    )
    db.commit()
    db.refresh(rel)
    analyze_gaps_for_incident(db, rel.incident_id)
    return RelationshipResponse.model_validate(rel)


@router.get("/incidents/{incident_id}/graph", response_model=GraphResponse)
def get_incident_graph(
    incident_id: str,
    rebuild: bool = False,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    if rebuild:
        rebuild_graph_for_incident(db, incident_id)
    return _serialize_graph(db, incident_id)


@router.get("/incidents/{incident_id}/relationships", response_model=List[RelationshipResponse])
def list_incident_relationships(
    incident_id: str,
    status_filter: Optional[str] = Query(default=None, alias="status"),
    matching_method: Optional[str] = Query(default=None),
    cross_evidence_only: bool = Query(default=False),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    q = db.query(EvidenceRelationship).filter(EvidenceRelationship.incident_id == incident_id)
    if status_filter:
        q = q.filter(EvidenceRelationship.review_status == status_filter.upper())
    if matching_method:
        q = q.filter(EvidenceRelationship.matching_method == matching_method.upper())
    if cross_evidence_only:
        q = q.filter(
            EvidenceRelationship.source_node_type == "EVIDENCE",
            EvidenceRelationship.target_node_type == "EVIDENCE",
        )
    rels = q.order_by(EvidenceRelationship.confidence.desc(), EvidenceRelationship.created_at).all()
    return [RelationshipResponse.model_validate(r) for r in rels]


@router.post(
    "/incidents/{incident_id}/relationships",
    response_model=RelationshipResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_manual_relationship(
    incident_id: str,
    payload: RelationshipCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    incident = get_owned_incident(incident_id, current_user, db)
    if payload.source_node_id == payload.target_node_id and payload.source_node_type == payload.target_node_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Source and target nodes cannot be identical.",
        )

    rel = EvidenceRelationship(
        incident_id=incident.id,
        source_node_type=payload.source_node_type,
        source_node_id=payload.source_node_id,
        target_node_type=payload.target_node_type,
        target_node_id=payload.target_node_id,
        relationship_type=payload.relationship_type.strip().upper(),
        confidence=1.0,
        explanation=payload.explanation.strip(),
        supporting_evidence_ids=payload.supporting_evidence_ids,
        review_status="USER_LINKED",
        generation_method="MANUAL_USER_LINK",
        matching_method="MANUAL",
        reviewed_at=utcnow(),
    )
    db.add(rel)
    incident.updated_at = utcnow()
    db.flush()

    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=incident.id,
        action="RELATIONSHIP_CREATED_MANUAL",
        resource_type="EVIDENCE_RELATIONSHIP",
        resource_id=rel.id,
        details={"type": rel.relationship_type, "explanation": rel.explanation},
    )
    db.commit()
    db.refresh(rel)
    analyze_gaps_for_incident(db, incident.id)
    return RelationshipResponse.model_validate(rel)


@router.patch("/relationships/{relationship_id}/review", response_model=RelationshipResponse)
def review_relationship(
    relationship_id: str,
    payload: RelationshipReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rel = get_owned_relationship(relationship_id, current_user, db)
    return _apply_review_decision(rel, payload.decision, current_user, db)


@router.post(
    "/incidents/{incident_id}/relationships/{relationship_id}/review",
    response_model=RelationshipResponse,
)
def review_incident_relationship(
    incident_id: str,
    relationship_id: str,
    payload: RelationshipReviewRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    get_owned_incident(incident_id, current_user, db)
    rel = get_owned_relationship(relationship_id, current_user, db)
    if rel.incident_id != incident_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Relationship does not belong to this incident.",
        )
    return _apply_review_decision(rel, payload.decision, current_user, db)


@router.delete("/relationships/{relationship_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_relationship(
    relationship_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rel = get_owned_relationship(relationship_id, current_user, db)
    inc_id = rel.incident_id
    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=inc_id,
        action="RELATIONSHIP_DELETED",
        resource_type="EVIDENCE_RELATIONSHIP",
        resource_id=rel.id,
    )
    db.delete(rel)
    db.commit()
    analyze_gaps_for_incident(db, inc_id)
    return None
