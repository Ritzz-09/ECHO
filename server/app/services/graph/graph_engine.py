from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Dict, List, Set, Tuple

import networkx as nx
from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.models.relationship import EvidenceRelationship


GRAPH_ENTITY_TYPES = {
    "PHONE_NUMBER",
    "EMAIL_ADDRESS",
    "URL",
    "DOMAIN",
    "TRANSACTION_ID",
    "UPI_REFERENCE",
    "ACCOUNT_IDENTIFIER",
    "AMOUNT",
    "PERSON_NAME",
    "ORGANIZATION",
}

HIGH_CONF_ENTITY_TYPES = {
    "PHONE_NUMBER": ("SAME_ENTITY", "normalized phone number"),
    "TRANSACTION_ID": ("SAME_TRANSACTION", "transaction reference"),
    "UPI_REFERENCE": ("SAME_TRANSACTION", "UPI payment reference"),
    "EMAIL_ADDRESS": ("SAME_ENTITY", "normalized email address"),
    "URL": ("SAME_ENTITY", "exact URL"),
    "DOMAIN": ("SAME_ENTITY", "domain name"),
    "ACCOUNT_IDENTIFIER": ("SAME_ENTITY", "account identifier"),
}


def canonical_entity_node_id(entity_type: str, normalized_value: str) -> str:
    return f"ENT::{entity_type}::{normalized_value}"


def rebuild_graph_for_incident(db: Session, incident_id: str) -> nx.MultiDiGraph:
    """
    Construct the Evidence Continuity Graph using NetworkX from actual extracted
    evidence, canonical entities, and timeline events.
    Preserves existing VERIFIED, REJECTED, and USER_LINKED relationships.
    Never automatically marks AI_SUGGESTED or UNCERTAIN edges as VERIFIED.
    """
    evidence_files = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id).all()
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).all()

    existing_rels = (
        db.query(EvidenceRelationship)
        .filter(EvidenceRelationship.incident_id == incident_id)
        .all()
    )

    # Preserve user-reviewed / manual edges by signature
    preserved_signatures: Dict[Tuple[str, str, str, str, str], EvidenceRelationship] = {}
    for rel in existing_rels:
        if rel.review_status in {"VERIFIED", "REJECTED", "USER_LINKED"}:
            sig = (
                rel.source_node_type,
                rel.source_node_id,
                rel.target_node_type,
                rel.target_node_id,
                rel.relationship_type,
            )
            preserved_signatures[sig] = rel
        else:
            db.delete(rel)
    db.flush()

    ev_by_id = {ev.id: ev for ev in evidence_files}

    def _upsert_rel(
        *,
        src_type: str,
        src_id: str,
        tgt_type: str,
        tgt_id: str,
        rel_type: str,
        confidence: float,
        explanation: str,
        supporting_ids: List[str],
        review_status: str,
        method: str,
    ) -> None:
        sig = (src_type, src_id, tgt_type, tgt_id, rel_type)
        rev_sig = (tgt_type, tgt_id, src_type, src_id, rel_type)
        if sig in preserved_signatures or rev_sig in preserved_signatures:
            return
        preserved_signatures[sig] = EvidenceRelationship(
            incident_id=incident_id,
            source_node_type=src_type,
            source_node_id=src_id,
            target_node_type=tgt_type,
            target_node_id=tgt_id,
            relationship_type=rel_type,
            confidence=round(confidence, 3),
            explanation=explanation,
            supporting_evidence_ids=list(dict.fromkeys(supporting_ids)),
            review_status=review_status,
            generation_method=method,
        )
        db.add(preserved_signatures[sig])

    # 1. EVIDENCE -> ENTITY (CONTAINS_ENTITY)
    canon_to_evidences: Dict[Tuple[str, str], Set[str]] = defaultdict(set)
    for ent in entities:
        if ent.entity_type not in GRAPH_ENTITY_TYPES:
            continue
        ent_node_id = canonical_entity_node_id(ent.entity_type, ent.normalized_value)
        canon_to_evidences[(ent.entity_type, ent.normalized_value)].add(ent.evidence_id)
        ev_name = ev_by_id[ent.evidence_id].original_filename if ent.evidence_id in ev_by_id else ent.evidence_id
        _upsert_rel(
            src_type="EVIDENCE",
            src_id=ent.evidence_id,
            tgt_type="ENTITY",
            tgt_id=ent_node_id,
            rel_type="CONTAINS_ENTITY",
            confidence=ent.confidence,
            explanation=(
                f"Evidence '{ev_name}' contains {ent.entity_type} '{ent.raw_value}' "
                f"(normalized: '{ent.normalized_value}') at {ent.source_location or 'document'}."
            ),
            supporting_ids=[ent.evidence_id],
            review_status="AI_SUGGESTED" if ent.needs_review or ent.confidence < 0.85 else "AI_SUGGESTED",
            method=ent.extraction_method,
        )

    # 2. EVENT -> EVIDENCE (REFERENCES)
    for evt in events:
        if evt.evidence_id and evt.evidence_id in ev_by_id:
            _upsert_rel(
                src_type="EVENT",
                src_id=evt.id,
                tgt_type="EVIDENCE",
                tgt_id=evt.evidence_id,
                rel_type="REFERENCES",
                confidence=max(0.75, evt.timestamp_confidence or 0.75),
                explanation=f"Timeline event '{evt.title}' was reconstructed from '{ev_by_id[evt.evidence_id].original_filename}'.",
                supporting_ids=[evt.evidence_id],
                review_status="AI_SUGGESTED",
                method=evt.extraction_method,
            )

    # 3. HIGH CONFIDENCE deterministic cross-evidence matches
    for (etype, norm_val), ev_ids in canon_to_evidences.items():
        if len(ev_ids) < 2:
            continue
        if etype in HIGH_CONF_ENTITY_TYPES:
            rel_type, label = HIGH_CONF_ENTITY_TYPES[etype]
            for ev_a, ev_b in sorted(combinations(sorted(ev_ids), 2)):
                name_a = ev_by_id[ev_a].original_filename
                name_b = ev_by_id[ev_b].original_filename
                _upsert_rel(
                    src_type="EVIDENCE",
                    src_id=ev_a,
                    tgt_type="EVIDENCE",
                    tgt_id=ev_b,
                    rel_type=rel_type,
                    confidence=0.95,
                    explanation=f"'{name_a}' and '{name_b}' share the exact {label} '{norm_val}'.",
                    supporting_ids=[ev_a, ev_b],
                    review_status="AI_SUGGESTED",
                    method="DETERMINISTIC_EXACT_MATCH",
                )
        elif etype == "AMOUNT":
            for ev_a, ev_b in sorted(combinations(sorted(ev_ids), 2)):
                name_a = ev_by_id[ev_a].original_filename
                name_b = ev_by_id[ev_b].original_filename
                _upsert_rel(
                    src_type="EVIDENCE",
                    src_id=ev_a,
                    tgt_type="EVIDENCE",
                    tgt_id=ev_b,
                    rel_type="POSSIBLY_RELATED_TO",
                    confidence=0.68,
                    explanation=f"'{name_a}' and '{name_b}' both reference the monetary amount '{norm_val}', which may indicate the same transaction.",
                    supporting_ids=[ev_a, ev_b],
                    review_status="UNCERTAIN",
                    method="SHARED_AMOUNT_MATCH",
                )

    # 4. LOW/MEDIUM CONFIDENCE partial / fuzzy matches (never auto-merged)
    txn_entries = [
        (ent.evidence_id, ent.normalized_value)
        for ent in entities
        if ent.entity_type == "TRANSACTION_ID"
    ]
    for ev_id, text_ev in ev_by_id.items():
        body = (text_ev.extracted_text or "")
        for other_ev_id, txn_val in txn_entries:
            if other_ev_id == ev_id:
                continue
            # Check trailing numeric token (e.g. 88421 from TXN-MB-20261118-88421)
            suffix_digits = txn_val.split("-")[-1]
            if len(suffix_digits) >= 5 and suffix_digits.isdigit() and suffix_digits in body and txn_val not in body.upper():
                _upsert_rel(
                    src_type="EVIDENCE",
                    src_id=ev_id,
                    tgt_type="EVIDENCE",
                    tgt_id=other_ev_id,
                    rel_type="POSSIBLY_RELATED_TO",
                    confidence=0.58,
                    explanation=(
                        f"'{text_ev.original_filename}' contains partial numeric reference '{suffix_digits}', "
                        f"which may correspond to transaction '{txn_val}' in '{ev_by_id[other_ev_id].original_filename}'."
                    ),
                    supporting_ids=[ev_id, other_ev_id],
                    review_status="UNCERTAIN",
                    method="PARTIAL_IDENTIFIER_MATCH",
                )

    # Fuzzy organization / person name similarity via RapidFuzz (flagged UNCERTAIN)
    name_ents = [e for e in entities if e.entity_type in {"PERSON_NAME", "ORGANIZATION"}]
    for ent_a, ent_b in combinations(name_ents, 2):
        if ent_a.evidence_id == ent_b.evidence_id:
            continue
        if ent_a.entity_type != ent_b.entity_type:
            continue
        score = fuzz.token_sort_ratio(ent_a.normalized_value.lower(), ent_b.normalized_value.lower())
        if 78 <= score < 100:
            _upsert_rel(
                src_type="EVIDENCE",
                src_id=ent_a.evidence_id,
                tgt_type="EVIDENCE",
                tgt_id=ent_b.evidence_id,
                rel_type="POSSIBLY_RELATED_TO",
                confidence=round(score / 100.0 * 0.75, 2),
                explanation=(
                    f"Similar {ent_a.entity_type.lower().replace('_', ' ')} names ('{ent_a.raw_value}' vs "
                    f"'{ent_b.raw_value}', similarity {score}%) require user verification before linking."
                ),
                supporting_ids=[ent_a.evidence_id, ent_b.evidence_id],
                review_status="UNCERTAIN",
                method="RAPIDFUZZ_NAME_SIMILARITY",
            )

    # 5. Chronological PRECEDES edges between valid unambiguous timestamped events
    timed_events = sorted(
        [
            e
            for e in events
            if e.normalized_timestamp is not None
            and e.timestamp_status == "VALID"
            and e.timestamp_precision == "EXACT"
        ],
        key=lambda x: x.normalized_timestamp,
    )
    for prev_evt, next_evt in zip(timed_events, timed_events[1:]):
        if prev_evt.normalized_timestamp < next_evt.normalized_timestamp:
            _upsert_rel(
                src_type="EVENT",
                src_id=prev_evt.id,
                tgt_type="EVENT",
                tgt_id=next_evt.id,
                rel_type="PRECEDES",
                confidence=0.82,
                explanation=(
                    f"'{prev_evt.title}' ({prev_evt.original_timestamp}) occurred prior to "
                    f"'{next_evt.title}' ({next_evt.original_timestamp})."
                ),
                supporting_ids=[i for i in (prev_evt.evidence_id, next_evt.evidence_id) if i],
                review_status="AI_SUGGESTED",
                method="TIMELINE_CHRONOLOGY",
            )

    db.commit()
    return build_networkx_graph(db, incident_id)


def build_networkx_graph(db: Session, incident_id: str) -> nx.MultiDiGraph:
    graph = nx.MultiDiGraph()

    evidence_files = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id).all()
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).all()
    relationships = (
        db.query(EvidenceRelationship)
        .filter(EvidenceRelationship.incident_id == incident_id)
        .all()
    )

    for ev in evidence_files:
        graph.add_node(
            ev.id,
            node_type="EVIDENCE",
            label=ev.original_filename,
            sub_type=ev.file_format,
            sha256_hash=ev.sha256_hash,
            processing_status=ev.processing_status,
            integrity_status=ev.integrity_status,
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
            confidence=rel.confidence,
            explanation=rel.explanation,
        )

    return graph
