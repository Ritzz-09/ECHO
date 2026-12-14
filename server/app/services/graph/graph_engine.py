from __future__ import annotations

from collections import defaultdict
from typing import Dict

import networkx as nx
from sqlalchemy.orm import Session

from app.models.contradiction import Contradiction
from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.models.relationship import EvidenceRelationship
from app.services.graph.relationship_engine import (
    GRAPH_ENTITY_TYPES,
    canonical_entity_node_id,
    discover_and_score_relationships,
)


def rebuild_graph_for_incident(db: Session, incident_id: str) -> nx.MultiDiGraph:
    """Discover & score relationships using the hybrid engine, then return the NetworkX graph."""
    discover_and_score_relationships(db, incident_id)
    return build_networkx_graph(db, incident_id)


def build_networkx_graph(db: Session, incident_id: str) -> nx.MultiDiGraph:
    graph = nx.MultiDiGraph()

    evidence_files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.incident_id == incident_id)
        .order_by(EvidenceFile.upload_timestamp)
        .all()
    )
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id).all()
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).all()
    relationships = (
        db.query(EvidenceRelationship)
        .filter(EvidenceRelationship.incident_id == incident_id)
        .all()
    )
    contradictions = db.query(Contradiction).filter(Contradiction.incident_id == incident_id).all()

    contradictions_by_ev: Dict[str, int] = defaultdict(int)
    for c in contradictions:
        if c.resolution_status == "UNRESOLVED":
            for eid in set(c.affected_evidence_ids):
                contradictions_by_ev[eid] += 1

    for idx, ev in enumerate(evidence_files, start=1):
        c_count = contradictions_by_ev.get(ev.id, 0)
        graph.add_node(
            ev.id,
            node_type="EVIDENCE",
            label=ev.original_filename,
            sub_type=ev.file_format,
            evidence_code=f"E{idx:03d}",
            sha256_hash=ev.sha256_hash,
            processing_status=ev.processing_status,
            integrity_status=ev.integrity_status,
            has_contradiction=c_count > 0,
            contradiction_count=c_count,
        )

    for ent in entities:
        if ent.entity_type not in GRAPH_ENTITY_TYPES:
            continue
        cid = canonical_entity_node_id(ent.entity_type, ent.normalized_value)
        if cid not in graph:
            graph.add_node(
                cid,
                node_type="ENTITY",
                label=ent.normalized_value,
                sub_type=ent.entity_type,
                raw_values=[ent.raw_value],
                needs_review=ent.needs_review,
            )
        else:
            raws = graph.nodes[cid].get("raw_values", [])
            if ent.raw_value not in raws:
                raws.append(ent.raw_value)

    for evt in events:
        graph.add_node(
            evt.id,
            node_type="EVENT",
            label=evt.title,
            sub_type=evt.timestamp_status,
            timestamp=evt.original_timestamp or "Missing timestamp",
            precision=evt.timestamp_precision,
            evidence_id=evt.evidence_id,
            has_contradiction=evt.timestamp_status == "CONFLICTING",
        )

    for rel in relationships:
        if rel.review_status == "REJECTED":
            continue
        graph.add_edge(
            rel.source_node_id,
            rel.target_node_id,
            key=rel.id,
            relationship_id=rel.id,
            relationship_type=rel.relationship_type,
            review_status=rel.review_status,
            matching_method=rel.matching_method,
            confidence=rel.confidence,
            explanation=rel.explanation,
        )

    return graph


__all__ = [
    "GRAPH_ENTITY_TYPES",
    "canonical_entity_node_id",
    "rebuild_graph_for_incident",
    "build_networkx_graph",
]
