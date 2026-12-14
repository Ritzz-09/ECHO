from __future__ import annotations

from collections import defaultdict
from itertools import combinations
from typing import Dict, List

from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.services.contradiction_engine.types import ContradictionCandidate


def analyze_timestamp_contradictions(
    files: List[EvidenceFile],
    entities: List[ExtractedEntity],
    events: List[IncidentEvent],
) -> List[ContradictionCandidate]:
    """
    Detect conflicting timestamps across records that appear to describe the same
    transaction or identical event stage. Does not flag normal progression across
    different stages (e.g., initial message vs support call).
    """
    ev_map = {f.id: f for f in files}
    txns_by_ev: Dict[str, set[str]] = defaultdict(set)
    for ent in entities:
        if ent.entity_type == "TRANSACTION_ID":
            txns_by_ev[ent.evidence_id].add(ent.normalized_value)

    results: List[ContradictionCandidate] = []
    seen_fp = set()

    # 1. Records sharing a TRANSACTION_ID with differing exact timestamps (> 2 minutes)
    events_by_txn: Dict[str, List[IncidentEvent]] = defaultdict(list)
    for evt in events:
        if not evt.evidence_id or evt.normalized_timestamp is None:
            continue
        for txn in txns_by_ev.get(evt.evidence_id, set()):
            events_by_txn[txn].append(evt)

    for txn, evts in events_by_txn.items():
        if len(evts) < 2:
            continue
        for a, b in combinations(evts, 2):
            if not a.evidence_id or not b.evidence_id or a.evidence_id == b.evidence_id:
                continue
            delta_sec = abs((a.normalized_timestamp - b.normalized_timestamp).total_seconds())
            if delta_sec > 120:
                ids = sorted([a.evidence_id, b.evidence_id])
                fp = f"TS_TXN::{txn}::{ids[0]}::{ids[1]}"
                if fp in seen_fp:
                    continue
                seen_fp.add(fp)
                fa, fb = ev_map[a.evidence_id], ev_map[b.evidence_id]
                mins = round(delta_sec / 60.0, 1)
                results.append(
                    ContradictionCandidate(
                        category="TIMESTAMP_CONTRADICTION",
                        severity="HIGH" if delta_sec >= 600 else "MEDIUM",
                        confidence=0.94,
                        fingerprint=fp,
                        affected_evidence_ids=ids,
                        conflicting_values=[
                            {
                                "evidence_id": fa.id,
                                "evidence_filename": fa.original_filename,
                                "field": "timestamp",
                                "raw_value": a.original_timestamp,
                                "normalized_value": a.normalized_timestamp.isoformat(),
                                "source_location": a.extraction_method,
                            },
                            {
                                "evidence_id": fb.id,
                                "evidence_filename": fb.original_filename,
                                "field": "timestamp",
                                "raw_value": b.original_timestamp,
                                "normalized_value": b.normalized_timestamp.isoformat(),
                                "source_location": b.extraction_method,
                            },
                        ],
                        source_locations=[a.extraction_method, b.extraction_method],
                        explanation=(
                            f"Records '{fa.original_filename}' ({a.original_timestamp}) and "
                            f"'{fb.original_filename}' ({b.original_timestamp}) both reference transaction "
                            f"'{txn}', but their timestamps disagree by {mins} minutes."
                        ),
                    )
                )

    return results
