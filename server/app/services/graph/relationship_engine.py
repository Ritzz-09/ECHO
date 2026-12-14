from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Any, Dict, List, Set, Tuple

from rapidfuzz import fuzz
from sqlalchemy.orm import Session

from app.models.contradiction import Contradiction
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
    "IP_ADDRESS",
    "SOCIAL_HANDLE",
}

CORE_IDENTIFIER_TYPES = {
    "PHONE_NUMBER": ("SAME_ENTITY", "phone number"),
    "TRANSACTION_ID": ("SAME_TRANSACTION", "transaction identifier"),
    "UPI_REFERENCE": ("SAME_TRANSACTION", "UPI payment reference"),
    "EMAIL_ADDRESS": ("SAME_ENTITY", "email address"),
    "URL": ("SAME_ENTITY", "URL"),
    "DOMAIN": ("SAME_ENTITY", "domain"),
    "ACCOUNT_IDENTIFIER": ("SAME_ENTITY", "account identifier"),
    "IP_ADDRESS": ("SAME_ENTITY", "IP address"),
    "SOCIAL_HANDLE": ("SAME_ENTITY", "social media handle"),
}


def canonical_entity_node_id(entity_type: str, normalized_value: str) -> str:
    return f"ENT::{entity_type}::{normalized_value}"


def discover_and_score_relationships(db: Session, incident_id: str) -> List[EvidenceRelationship]:
    """
    Hybrid Evidence Relationship Engine:
      A. Exact matching (identical raw/core identifiers)
      B. Normalized matching (formatted phones, case/domain URLs, equivalent dates)
      C. Fuzzy matching (RapidFuzz partial/name/domain similarity -> UNCERTAIN, never proof)
      D. Contextual matching (shared amounts + compatible timing -> supporting context only)

    Preserves all user-reviewed decisions (VERIFIED, REJECTED, USER_LINKED, CONFLICTING).
    Never automatically promotes system-suggested links to VERIFIED.
    """
    evidence_files = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id).all()
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).all()
    contradictions = db.query(Contradiction).filter(Contradiction.incident_id == incident_id).all()

    existing_rels = (
        db.query(EvidenceRelationship)
        .filter(EvidenceRelationship.incident_id == incident_id)
        .all()
    )

    preserved_signatures: Dict[Tuple[str, str, str, str, str], EvidenceRelationship] = {}
    for rel in existing_rels:
        if rel.review_status in {"VERIFIED", "REJECTED", "USER_LINKED", "CONFLICTING"} or rel.reviewed_at is not None:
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
    ev_events = {e.evidence_id: e for e in events if e.evidence_id}

    # Index active unresolved HIGH/MEDIUM contradictions by pair of evidence IDs
    conflicting_pairs: Set[Tuple[str, str]] = set()
    for c in contradictions:
        if c.resolution_status == "UNRESOLVED" and c.severity in {"HIGH", "MEDIUM"}:
            for a, b in combinations(sorted(set(c.affected_evidence_ids)), 2):
                conflicting_pairs.add((a, b))

    def _upsert(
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
        generation_method: str,
        matching_method: str,
        related_entity: str | None = None,
        supporting_entities: List[Dict[str, Any]] | None = None,
    ) -> None:
        sig = (src_type, src_id, tgt_type, tgt_id, rel_type)
        rev_sig = (tgt_type, tgt_id, src_type, src_id, rel_type)
        if sig in preserved_signatures or rev_sig in preserved_signatures:
            return
        rel = EvidenceRelationship(
            incident_id=incident_id,
            source_node_type=src_type,
            source_node_id=src_id,
            target_node_type=tgt_type,
            target_node_id=tgt_id,
            relationship_type=rel_type,
            confidence=round(min(0.99, max(0.1, confidence)), 3),
            explanation=explanation,
            supporting_evidence_ids=list(dict.fromkeys(supporting_ids)),
            review_status=review_status,
            generation_method=generation_method,
            matching_method=matching_method,
            related_entity=related_entity,
            supporting_entities=supporting_entities or [],
        )
        preserved_signatures[sig] = rel
        db.add(rel)

    # 1. EVIDENCE -> ENTITY structural provenance
    canon_entities: Dict[Tuple[str, str], List[ExtractedEntity]] = defaultdict(list)
    for ent in entities:
        if ent.entity_type not in GRAPH_ENTITY_TYPES:
            continue
        canon_entities[(ent.entity_type, ent.normalized_value)].append(ent)
        ent_node_id = canonical_entity_node_id(ent.entity_type, ent.normalized_value)
        ev_name = ev_by_id[ent.evidence_id].original_filename if ent.evidence_id in ev_by_id else ent.evidence_id
        _upsert(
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
            review_status="AI_SUGGESTED",
            generation_method=ent.extraction_method,
            matching_method="EXACT",
            related_entity=f"{ent.entity_type}:{ent.normalized_value}",
            supporting_entities=[
                {
                    "entity_type": ent.entity_type,
                    "raw_value": ent.raw_value,
                    "normalized_value": ent.normalized_value,
                    "source_location": ent.source_location,
                }
            ],
        )

    # 2. EVENT -> EVIDENCE provenance
    for evt in events:
        if evt.evidence_id and evt.evidence_id in ev_by_id:
            _upsert(
                src_type="EVENT",
                src_id=evt.id,
                tgt_type="EVIDENCE",
                tgt_id=evt.evidence_id,
                rel_type="REFERENCES",
                confidence=max(0.75, evt.timestamp_confidence or 0.75),
                explanation=f"Timeline event '{evt.title}' was reconstructed from '{ev_by_id[evt.evidence_id].original_filename}'.",
                supporting_ids=[evt.evidence_id],
                review_status="CONFLICTING" if evt.timestamp_status == "CONFLICTING" else "AI_SUGGESTED",
                generation_method=evt.extraction_method,
                matching_method="EXACT",
                related_entity=evt.original_timestamp,
            )

    # 3. Hybrid Cross-Evidence Discovery (EXACT & NORMALIZED)
    pair_shared_entities: Dict[Tuple[str, str], List[Dict[str, Any]]] = defaultdict(list)

    for (etype, norm_val), ent_list in canon_entities.items():
        by_ev: Dict[str, List[ExtractedEntity]] = defaultdict(list)
        for e in ent_list:
            by_ev[e.evidence_id].append(e)
        if len(by_ev) < 2:
            continue

        if etype in CORE_IDENTIFIER_TYPES:
            rel_type, label = CORE_IDENTIFIER_TYPES[etype]
            for ev_a, ev_b in sorted(combinations(sorted(by_ev.keys()), 2)):
                raws_a = {e.raw_value.strip() for e in by_ev[ev_a]}
                raws_b = {e.raw_value.strip() for e in by_ev[ev_b]}
                is_raw_exact = bool(raws_a & raws_b)
                method = "EXACT" if is_raw_exact else "NORMALIZED"
                base_conf = 0.96 if is_raw_exact else 0.91
                pair_shared_entities[(ev_a, ev_b)].append(
                    {
                        "entity_type": etype,
                        "normalized_value": norm_val,
                        "raw_a": next(iter(raws_a)),
                        "raw_b": next(iter(raws_b)),
                        "matching_method": method,
                    }
                )
                name_a = ev_by_id[ev_a].original_filename
                name_b = ev_by_id[ev_b].original_filename
                pair_key = (min(ev_a, ev_b), max(ev_a, ev_b))
                status_val = "CONFLICTING" if pair_key in conflicting_pairs and etype == "TRANSACTION_ID" else "AI_SUGGESTED"

                _upsert(
                    src_type="EVIDENCE",
                    src_id=ev_a,
                    tgt_type="EVIDENCE",
                    tgt_id=ev_b,
                    rel_type=rel_type,
                    confidence=base_conf,
                    explanation=(
                        f"'{name_a}' and '{name_b}' share the {method.lower()} {label} '{norm_val}'."
                        + (
                            " Note: A contradiction was detected between these two artifacts."
                            if status_val == "CONFLICTING"
                            else ""
                        )
                    ),
                    supporting_ids=[ev_a, ev_b],
                    review_status=status_val,
                    generation_method="DETERMINISTIC_EXACT_MATCH" if is_raw_exact else "NORMALIZED_IDENTIFIER_MATCH",
                    matching_method=method,
                    related_entity=f"{etype}:{norm_val}",
                    supporting_entities=[
                        {
                            "entity_type": etype,
                            "normalized_value": norm_val,
                            "raw_values": sorted(raws_a | raws_b),
                        }
                    ],
                )

    # 4. CONTEXTUAL MATCHING (shared monetary amounts + compatible event timing; supporting context only)
    for (etype, norm_val), ent_list in canon_entities.items():
        if etype != "AMOUNT":
            continue
        by_ev = defaultdict(list)
        for e in ent_list:
            by_ev[e.evidence_id].append(e)
        if len(by_ev) < 2:
            continue
        for ev_a, ev_b in sorted(combinations(sorted(by_ev.keys()), 2)):
            name_a = ev_by_id[ev_a].original_filename
            name_b = ev_by_id[ev_b].original_filename
            evt_a = ev_events.get(ev_a)
            evt_b = ev_events.get(ev_b)
            same_day_context = (
                evt_a
                and evt_b
                and evt_a.normalized_timestamp
                and evt_b.normalized_timestamp
                and evt_a.normalized_timestamp.date() == evt_b.normalized_timestamp.date()
            )
            shared_count = len(pair_shared_entities.get((ev_a, ev_b), []))
            conf = 0.72 if (same_day_context or shared_count > 0) else 0.58
            context_note = " on the same calendar date" if same_day_context else ""
            _upsert(
                src_type="EVIDENCE",
                src_id=ev_a,
                tgt_type="EVIDENCE",
                tgt_id=ev_b,
                rel_type="POSSIBLY_RELATED_TO",
                confidence=conf,
                explanation=(
                    f"'{name_a}' and '{name_b}' both reference monetary amount '{norm_val}'{context_note}. "
                    "Amount and timing proximity are contextual indicators only and require user confirmation."
                ),
                supporting_ids=[ev_a, ev_b],
                review_status="UNCERTAIN",
                generation_method="CONTEXTUAL_AMOUNT_TIMING_MATCH",
                matching_method="CONTEXTUAL",
                related_entity=f"AMOUNT:{norm_val}",
                supporting_entities=[{"entity_type": "AMOUNT", "normalized_value": norm_val}],
            )

    # 5. FUZZY MATCHING (partial txn suffix & RapidFuzz name/org similarity -> never identity proof)
    txn_entries = [(e.evidence_id, e.normalized_value) for e in entities if e.entity_type == "TRANSACTION_ID"]
    for ev_id, text_ev in ev_by_id.items():
        body = text_ev.extracted_text or ""
        for other_ev_id, txn_val in txn_entries:
            if other_ev_id == ev_id:
                continue
            suffix_digits = txn_val.split("-")[-1]
            if len(suffix_digits) >= 5 and suffix_digits.isdigit() and suffix_digits in body and txn_val not in body.upper():
                _upsert(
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
                    generation_method="PARTIAL_IDENTIFIER_MATCH",
                    matching_method="FUZZY",
                    related_entity=f"PARTIAL_TXN:{suffix_digits}",
                )

    name_ents = [e for e in entities if e.entity_type in {"PERSON_NAME", "ORGANIZATION"}]
    for ent_a, ent_b in combinations(name_ents, 2):
        if ent_a.evidence_id == ent_b.evidence_id or ent_a.entity_type != ent_b.entity_type:
            continue
        score = fuzz.token_sort_ratio(ent_a.normalized_value.lower(), ent_b.normalized_value.lower())
        if 78 <= score < 100:
            _upsert(
                src_type="EVIDENCE",
                src_id=ent_a.evidence_id,
                tgt_type="EVIDENCE",
                tgt_id=ent_b.evidence_id,
                rel_type="POSSIBLY_RELATED_TO",
                confidence=round(score / 100.0 * 0.72, 2),
                explanation=(
                    f"Fuzzy similarity ({score}%) between {ent_a.entity_type.lower().replace('_', ' ')} "
                    f"'{ent_a.raw_value}' and '{ent_b.raw_value}'. Fuzzy similarity alone is not identity proof."
                ),
                supporting_ids=[ent_a.evidence_id, ent_b.evidence_id],
                review_status="UNCERTAIN",
                generation_method="RAPIDFUZZ_NAME_SIMILARITY",
                matching_method="FUZZY",
                related_entity=f"{ent_a.entity_type}:{ent_a.raw_value} ~ {ent_b.raw_value}",
            )

    # 6. Chronological PRECEDES edges for unambiguous exact events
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
            _upsert(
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
                generation_method="TIMELINE_CHRONOLOGY",
                matching_method="CONTEXTUAL",
            )

    db.commit()
    return (
        db.query(EvidenceRelationship)
        .filter(EvidenceRelationship.incident_id == incident_id)
        .all()
    )
