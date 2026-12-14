from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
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
        "rejected": sum(1 for e in edges if e.review_status == "REJECTED"),
    }
    return GraphResponse(incident_id=incident_id, nodes=nodes, edges=edges, stats=stats)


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

    decision_map = {
        "APPROVE": ("VERIFIED", "RELATIONSHIP_APPROVED"),
        "REJECT": ("REJECTED", "RELATIONSHIP_REJECTED"),
        "UNCERTAIN": ("UNCERTAIN", "RELATIONSHIP_MARKED_UNCERTAIN"),
    }
    new_status, audit_action = decision_map[payload.decision]
    rel.review_status = new_status
    rel.reviewed_at = utcnow()

    record_audit_event(
        db,
        user_id=current_user.id,
        incident_id=rel.incident_id,
        action=audit_action,
        resource_type="EVIDENCE_RELATIONSHIP",
        resource_id=rel.id,
        details={"decision": payload.decision, "new_status": new_status},
    )
    db.commit()
    db.refresh(rel)
    analyze_gaps_for_incident(db, rel.incident_id)
    return RelationshipResponse.model_validate(rel)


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
