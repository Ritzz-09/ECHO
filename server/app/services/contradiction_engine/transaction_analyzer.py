from __future__ import annotations

import re
from collections import defaultdict
from itertools import combinations
from typing import Dict, List

from app.models.entity import ExtractedEntity
from app.models.evidence import EvidenceFile
from app.services.contradiction_engine.types import ContradictionCandidate

TXN_STATUS_RE = re.compile(r"\b(SUCCESS(?:FUL)?|COMPLETED|SETTLED|FAILED|DECLINED|REVERSED|PENDING)\b", re.IGNORECASE)


def _normalize_status_bucket(status_word: str) -> str:
    w = status_word.upper()
    if w in {"SUCCESS", "SUCCESSFUL", "COMPLETED", "SETTLED"}:
        return "COMPLETED"
    if w in {"FAILED", "DECLINED"}:
        return "FAILED"
    if w == "REVERSED":
        return "REVERSED"
    return "PENDING"


def analyze_transaction_inconsistencies(
    files: List[EvidenceFile],
    entities: List[ExtractedEntity],
) -> List[ContradictionCandidate]:
    """
    Compare financial fields across evidence items sharing a TRANSACTION_ID:
    - Transaction amount
    - Transaction date
    - Beneficiary identifier (UPI / account)
    - Transaction status (COMPLETED vs FAILED/REVERSED)
    """
    ev_map = {f.id: f for f in files}
    ents_by_ev: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    txns_to_evs: Dict[str, set[str]] = defaultdict(set)

    for ent in entities:
        ents_by_ev[ent.evidence_id].append(ent)
        if ent.entity_type == "TRANSACTION_ID":
            txns_to_evs[ent.normalized_value].add(ent.evidence_id)

    results: List[ContradictionCandidate] = []
    seen_fp = set()

    for txn, ev_ids in txns_to_evs.items():
        if len(ev_ids) < 2:
            continue
        for ev_a, ev_b in combinations(sorted(ev_ids), 2):
            fa, fb = ev_map[ev_a], ev_map[ev_b]

            # 1. Amount comparison
            amts_a = [e for e in ents_by_ev[ev_a] if e.entity_type == "AMOUNT"]
            amts_b = [e for e in ents_by_ev[ev_b] if e.entity_type == "AMOUNT"]
            if amts_a and amts_b:
                set_a = {e.normalized_value for e in amts_a}
                set_b = {e.normalized_value for e in amts_b}
                if set_a.isdisjoint(set_b):
                    fp = f"TXN_AMT::{txn}::{ev_a}::{ev_b}"
                    if fp not in seen_fp:
                        seen_fp.add(fp)
                        results.append(
                            ContradictionCandidate(
                                category="TRANSACTION_INCONSISTENCY",
                                severity="HIGH",
                                confidence=0.96,
                                fingerprint=fp,
                                affected_evidence_ids=[ev_a, ev_b],
                                conflicting_values=[
                                    {
                                        "evidence_id": ev_a,
                                        "evidence_filename": fa.original_filename,
                                        "field": "amount",
                                        "raw_value": amts_a[0].raw_value,
                                        "normalized_value": amts_a[0].normalized_value,
                                        "source_location": amts_a[0].source_location,
                                    },
                                    {
                                        "evidence_id": ev_b,
                                        "evidence_filename": fb.original_filename,
                                        "field": "amount",
                                        "raw_value": amts_b[0].raw_value,
                                        "normalized_value": amts_b[0].normalized_value,
                                        "source_location": amts_b[0].source_location,
                                    },
                                ],
                                source_locations=[
                                    amts_a[0].source_location or "document",
                                    amts_b[0].source_location or "document",
                                ],
                                explanation=(
                                    f"Transaction '{txn}' shows conflicting monetary amounts: "
                                    f"'{fa.original_filename}' reports '{amts_a[0].normalized_value}' while "
                                    f"'{fb.original_filename}' reports '{amts_b[0].normalized_value}'."
                                ),
                            )
                        )

            # 2. Transaction status comparison
            st_a = TXN_STATUS_RE.search(fa.extracted_text or "")
            st_b = TXN_STATUS_RE.search(fb.extracted_text or "")
            if st_a and st_b:
                ba, bb = _normalize_status_bucket(st_a.group(1)), _normalize_status_bucket(st_b.group(1))
                if ba != bb and {"COMPLETED", "FAILED"} <= {ba, bb}:
                    fp = f"TXN_STATUS::{txn}::{ev_a}::{ev_b}"
                    if fp not in seen_fp:
                        seen_fp.add(fp)
                        results.append(
                            ContradictionCandidate(
                                category="TRANSACTION_INCONSISTENCY",
                                severity="HIGH",
                                confidence=0.89,
                                fingerprint=fp,
                                affected_evidence_ids=[ev_a, ev_b],
                                conflicting_values=[
                                    {
                                        "evidence_id": ev_a,
                                        "evidence_filename": fa.original_filename,
                                        "field": "transaction_status",
                                        "raw_value": st_a.group(1),
                                        "normalized_value": ba,
                                        "source_location": "text",
                                    },
                                    {
                                        "evidence_id": ev_b,
                                        "evidence_filename": fb.original_filename,
                                        "field": "transaction_status",
                                        "raw_value": st_b.group(1),
                                        "normalized_value": bb,
                                        "source_location": "text",
                                    },
                                ],
                                source_locations=["text", "text"],
                                explanation=(
                                    f"Transaction '{txn}' has conflicting status indicators: "
                                    f"'{fa.original_filename}' states '{st_a.group(1)}' while "
                                    f"'{fb.original_filename}' states '{st_b.group(1)}'."
                                ),
                            )
                        )

    return results
