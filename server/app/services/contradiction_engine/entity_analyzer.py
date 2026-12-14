from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Dict, List

from app.models.entity import ExtractedEntity
from app.models.evidence import EvidenceFile
from app.models.relationship import EvidenceRelationship
from app.services.contradiction_engine.types import ContradictionCandidate


def analyze_entity_inconsistencies(
    files: List[EvidenceFile],
    entities: List[ExtractedEntity],
    relationships: List[EvidenceRelationship],
) -> List[ContradictionCandidate]:
    """
    Detect inconsistent entity identifiers (phone numbers, UPI IDs, beneficiary accounts)
    when two artifacts are anchored to the same transaction or explicitly linked by the user.
    Does not flag distinct numbers across unrelated events.
    """
    ev_map = {f.id: f for f in files}
    ents_by_ev: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    for ent in entities:
        ents_by_ev[ent.evidence_id].append(ent)

    # Pairs anchored by shared TRANSACTION_ID or USER_LINKED/VERIFIED relationship
    anchored_pairs: Dict[tuple[str, str], str] = {}

    txns_to_evs: Dict[str, set[str]] = defaultdict(set)
    for ent in entities:
        if ent.entity_type == "TRANSACTION_ID":
            txns_to_evs[ent.normalized_value].add(ent.evidence_id)

    for txn, ev_ids in txns_to_evs.items():
        for a, b in combinations(sorted(ev_ids), 2):
            anchored_pairs[(a, b)] = f"shared transaction {txn}"

    for rel in relationships:
        if (
            rel.source_node_type == "EVIDENCE"
            and rel.target_node_type == "EVIDENCE"
            and rel.review_status in {"VERIFIED", "USER_LINKED"}
        ):
            pair = (min(rel.source_node_id, rel.target_node_id), max(rel.source_node_id, rel.target_node_id))
            anchored_pairs.setdefault(pair, f"user-confirmed link ({rel.relationship_type})")

    results: List[ContradictionCandidate] = []
    checked_types = ("PHONE_NUMBER", "UPI_REFERENCE", "ACCOUNT_IDENTIFIER")

    for (ev_a, ev_b), anchor_reason in anchored_pairs.items():
        if ev_a not in ev_map or ev_b not in ev_map:
            continue
        fa, fb = ev_map[ev_a], ev_map[ev_b]
        for etype in checked_types:
            vals_a = [e for e in ents_by_ev[ev_a] if e.entity_type == etype]
            vals_b = [e for e in ents_by_ev[ev_b] if e.entity_type == etype]
            norms_a = {e.normalized_value for e in vals_a}
            norms_b = {e.normalized_value for e in vals_b}
            if norms_a and norms_b and norms_a.isdisjoint(norms_b):
                fp = f"ENT_INCON::{etype}::{ev_a}::{ev_b}"
                results.append(
                    ContradictionCandidate(
                        category="ENTITY_INCONSISTENCY",
                        severity="MEDIUM",
                        confidence=0.84,
                        fingerprint=fp,
                        affected_evidence_ids=[ev_a, ev_b],
                        conflicting_values=[
                            {
                                "evidence_id": ev_a,
                                "evidence_filename": fa.original_filename,
                                "field": etype,
                                "raw_value": vals_a[0].raw_value,
                                "normalized_value": vals_a[0].normalized_value,
                                "source_location": vals_a[0].source_location,
                            },
                            {
                                "evidence_id": ev_b,
                                "evidence_filename": fb.original_filename,
                                "field": etype,
                                "raw_value": vals_b[0].raw_value,
                                "normalized_value": vals_b[0].normalized_value,
                                "source_location": vals_b[0].source_location,
                            },
                        ],
                        source_locations=[
                            vals_a[0].source_location or "document",
                            vals_b[0].source_location or "document",
                        ],
                        explanation=(
                            f"Artifacts '{fa.original_filename}' and '{fb.original_filename}' are connected via "
                            f"{anchor_reason}, yet report different {etype.lower().replace('_', ' ')} values "
                            f"('{vals_a[0].normalized_value}' vs '{vals_b[0].normalized_value}')."
                        ),
                    )
                )

    return results
