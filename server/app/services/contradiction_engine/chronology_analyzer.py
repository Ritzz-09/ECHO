from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.services.contradiction_engine.types import ContradictionCandidate


def analyze_chronological_inconsistencies(
    files: List[EvidenceFile],
    entities: List[ExtractedEntity],
    events: List[IncidentEvent],
) -> List[ContradictionCandidate]:
    """
    Detect:
      1. Unexpected chronological ordering (e.g., bank debit alert email timestamped BEFORE
         the payment receipt for the same transaction, or transaction occurring before initial contact).
      2. Missing timestamps or unspecified timezones flagged as chronological uncertainty
         without inventing missing timestamps.
    """
    ev_map = {f.id: f for f in files}
    txns_by_ev: Dict[str, set[str]] = defaultdict(set)
    for ent in entities:
        if ent.entity_type == "TRANSACTION_ID":
            txns_by_ev[ent.evidence_id].add(ent.normalized_value)

    results: List[ContradictionCandidate] = []
    seen_fp = set()

    # 1. Impossible / inverted stage ordering for same transaction
    events_by_txn: Dict[str, List[IncidentEvent]] = defaultdict(list)
    for evt in events:
        if evt.evidence_id and evt.normalized_timestamp is not None:
            for txn in txns_by_ev.get(evt.evidence_id, set()):
                events_by_txn[txn].append(evt)

    for txn, evts in events_by_txn.items():
        tx_evts = [e for e in evts if e.event_type == "TRANSACTION_RECORDED"]
        notif_evts = [e for e in evts if e.event_type == "NOTIFICATION_RECEIVED"]
        for te in tx_evts:
            for ne in notif_evts:
                if ne.normalized_timestamp < te.normalized_timestamp:
                    ids = sorted([te.evidence_id, ne.evidence_id])
                    fp = f"CHRONO_ORDER::{txn}::{ids[0]}::{ids[1]}"
                    if fp not in seen_fp:
                        seen_fp.add(fp)
                        results.append(
                            ContradictionCandidate(
                                category="CHRONOLOGICAL_INCONSISTENCY",
                                severity="MEDIUM",
                                confidence=0.86,
                                fingerprint=fp,
                                affected_evidence_ids=ids,
                                conflicting_values=[
                                    {
                                        "evidence_id": te.evidence_id,
                                        "evidence_filename": ev_map[te.evidence_id].original_filename,
                                        "field": "transaction_execution_time",
                                        "raw_value": te.original_timestamp,
                                        "normalized_value": te.normalized_timestamp.isoformat(),
                                        "source_location": te.extraction_method,
                                    },
                                    {
                                        "evidence_id": ne.evidence_id,
                                        "evidence_filename": ev_map[ne.evidence_id].original_filename,
                                        "field": "notification_time",
                                        "raw_value": ne.original_timestamp,
                                        "normalized_value": ne.normalized_timestamp.isoformat(),
                                        "source_location": ne.extraction_method,
                                    },
                                ],
                                source_locations=[te.extraction_method, ne.extraction_method],
                                explanation=(
                                    f"Notification '{ev_map[ne.evidence_id].original_filename}' ({ne.original_timestamp}) "
                                    f"is timestamped earlier than the payment receipt '{ev_map[te.evidence_id].original_filename}' "
                                    f"({te.original_timestamp}) for transaction '{txn}'."
                                ),
                            )
                        )

    # 2. Events with missing timestamp or unspecified timezone
    for evt in events:
        if not evt.evidence_id or evt.evidence_id not in ev_map:
            continue
        f = ev_map[evt.evidence_id]
        if evt.timestamp_status == "MISSING":
            fp = f"CHRONO_MISSING::{evt.evidence_id}"
            if fp not in seen_fp:
                seen_fp.add(fp)
                results.append(
                    ContradictionCandidate(
                        category="CHRONOLOGICAL_INCONSISTENCY",
                        severity="LOW",
                        confidence=0.95,
                        fingerprint=fp,
                        affected_evidence_ids=[evt.evidence_id],
                        conflicting_values=[
                            {
                                "evidence_id": evt.evidence_id,
                                "evidence_filename": f.original_filename,
                                "field": "timestamp",
                                "raw_value": None,
                                "normalized_value": "MISSING",
                                "source_location": "document",
                            }
                        ],
                        source_locations=["document"],
                        explanation=(
                            f"Artifact '{f.original_filename}' has no embedded timestamp. "
                            "ECHO kept its timestamp missing rather than substituting upload time."
                        ),
                    )
                )
        elif evt.timezone_str in {"UNSPECIFIED", "UNSPECIFIED(UTC)", "EXIF_LOCAL"}:
            fp = f"CHRONO_TZ::{evt.evidence_id}"
            if fp not in seen_fp:
                seen_fp.add(fp)
                results.append(
                    ContradictionCandidate(
                        category="CHRONOLOGICAL_INCONSISTENCY",
                        severity="LOW",
                        confidence=0.80,
                        fingerprint=fp,
                        affected_evidence_ids=[evt.evidence_id],
                        conflicting_values=[
                            {
                                "evidence_id": evt.evidence_id,
                                "evidence_filename": f.original_filename,
                                "field": "timezone",
                                "raw_value": evt.original_timestamp,
                                "normalized_value": evt.timezone_str,
                                "source_location": evt.extraction_method,
                            }
                        ],
                        source_locations=[evt.extraction_method],
                        explanation=(
                            f"Timestamp '{evt.original_timestamp}' in '{f.original_filename}' lacks an explicit timezone "
                            f"({evt.timezone_str}), which may affect exact cross-artifact ordering."
                        ),
                    )
                )

    return results
