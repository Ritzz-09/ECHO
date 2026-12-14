from __future__ import annotations

from typing import Dict, List

from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.models.contradiction import Contradiction
from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.models.gap import EvidenceGap
from app.models.incident import Incident
from app.models.relationship import EvidenceRelationship

PROFILE_BANKING = "ONLINE_BANKING_IMPERSONATION"

BANKING_REQUIREMENTS = [
    {
        "key": "suspicious_phone_number",
        "title": "Suspicious Phone Number",
        "description": "Phone number used by the suspected impersonator or fake support desk.",
        "category": "Communication Identifiers",
        "recommendation": "Upload screenshots or call logs containing the caller/sender phone number if available.",
    },
    {
        "key": "suspicious_url",
        "title": "Suspicious Website URL / Domain",
        "description": "Phishing or impersonation web link shared during the incident.",
        "category": "Technical Indicators",
        "recommendation": "Record the suspicious URL or domain from messages or browser history (do not visit or execute it).",
    },
    {
        "key": "original_message",
        "title": "Original Impersonation Message",
        "description": "Initial SMS, WhatsApp, or chat message initiating contact.",
        "category": "Communication Artifacts",
        "recommendation": "Include the original chat export or full screenshot showing message context.",
    },
    {
        "key": "transaction_amount",
        "title": "Transaction Amount",
        "description": "Monetary value transferred or disputed.",
        "category": "Financial Records",
        "recommendation": "Provide a payment receipt, statement line, or alert mentioning the exact transaction amount.",
    },
    {
        "key": "transaction_identifier",
        "title": "Transaction Reference / UTR / UPI ID",
        "description": "Unique payment reference identifier for tracing the transfer.",
        "category": "Financial Records",
        "recommendation": "Add the complete transaction receipt or bank SMS showing the UTR or transaction ID if available.",
    },
    {
        "key": "transaction_timestamp",
        "title": "Consistent Transaction Timestamp",
        "description": "Exact date and time of the financial transfer without unresolved discrepancies.",
        "category": "Chronology & Integrity",
        "recommendation": "Review any conflicting timestamps across payment receipts and bank emails, and include timezone context.",
    },
    {
        "key": "beneficiary_details",
        "title": "Beneficiary Account / Recipient Details",
        "description": "Destination account number, UPI handle, or recipient name.",
        "category": "Financial Records",
        "recommendation": "Include the beneficiary account or UPI handle shown on the payment confirmation if available.",
    },
    {
        "key": "banking_notification",
        "title": "Banking Notification / Email Header Record",
        "description": "Original email (.eml) or official debit alert with sender headers.",
        "category": "Communication Artifacts",
        "recommendation": "Export and upload the original .eml email file rather than only a screenshot so headers can be inspected.",
    },
    {
        "key": "call_record",
        "title": "Support Call Record / Log",
        "description": "Call log or CSV export documenting voice contact with the suspected representative.",
        "category": "Communication Artifacts",
        "recommendation": "Export call log history (date, number, duration) if phone contact occurred.",
    },
    {
        "key": "relationship_verification",
        "title": "User-Reviewed Evidence Connections",
        "description": "Confirmation of system-suggested links between communication and financial artifacts.",
        "category": "Graph Continuity",
        "recommendation": "Review pending AI-suggested relationships in the Evidence Graph and approve or reject each link.",
    },
]


def analyze_gaps_for_incident(db: Session, incident_id: str) -> List[EvidenceGap]:
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        return []

    files = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id).all()
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).all()
    rels = db.query(EvidenceRelationship).filter(EvidenceRelationship.incident_id == incident_id).all()

    existing_gaps = {
        g.requirement_key: g
        for g in db.query(EvidenceGap).filter(EvidenceGap.incident_id == incident_id).all()
    }

    def ev_ids_for_types(types: set[str]) -> List[str]:
        return list(dict.fromkeys([e.evidence_id for e in entities if e.entity_type in types]))

    evaluated: Dict[str, tuple[str, str, List[str]]] = {}

    # 1. Suspicious phone number
    phone_evs = ev_ids_for_types({"PHONE_NUMBER"})
    evaluated["suspicious_phone_number"] = (
        ("AVAILABLE", "Normalized phone number(s) extracted from uploaded evidence.", phone_evs)
        if phone_evs
        else ("MISSING", "No phone number has been extracted from current evidence.", [])
    )

    # 2. Suspicious URL
    url_evs = ev_ids_for_types({"URL", "DOMAIN"})
    evaluated["suspicious_url"] = (
        ("AVAILABLE", "Suspicious URL or domain identifier recorded without executing it.", url_evs)
        if url_evs
        else ("MISSING", "No suspicious URL or domain was found in uploaded evidence.", [])
    )

    # 3. Original message
    msg_evs = [
        f.id
        for f in files
        if any(k in f.original_filename.lower() for k in ("whatsapp", "sms", "chat", "message"))
        or (f.extracted_text and any(k in f.extracted_text.lower() for k in ("kyc", "message", "dear customer", "urgent")))
    ]
    evaluated["original_message"] = (
        ("AVAILABLE", "Message artifact(s) containing impersonation content are preserved.", msg_evs)
        if msg_evs
        else ("MISSING", "Original impersonation message screenshot or chat export has not been provided.", [])
    )

    # 4. Transaction amount (check for unresolved TRANSACTION_INCONSISTENCY)
    amt_evs = ev_ids_for_types({"AMOUNT"})
    unresolved_amt_contradictions = [
        c
        for c in db.query(Contradiction)
        .filter(
            Contradiction.incident_id == incident_id,
            Contradiction.category == "TRANSACTION_INCONSISTENCY",
            Contradiction.resolution_status == "UNRESOLVED",
        )
        .all()
    ]
    if unresolved_amt_contradictions:
        evaluated["transaction_amount"] = (
            "CONFLICTED",
            unresolved_amt_contradictions[0].explanation,
            unresolved_amt_contradictions[0].affected_evidence_ids,
        )
    else:
        evaluated["transaction_amount"] = (
            ("AVAILABLE", "Monetary amount extracted from financial evidence.", amt_evs)
            if amt_evs
            else ("MISSING", "No monetary transaction amount was identified in current evidence.", [])
        )

    # 5. Transaction identifier
    txn_evs = ev_ids_for_types({"TRANSACTION_ID"})
    evaluated["transaction_identifier"] = (
        ("AVAILABLE", "Transaction reference identifier extracted.", txn_evs)
        if txn_evs
        else ("MISSING", "No formal transaction reference / UTR was found.", [])
    )

    # 6. Transaction timestamp (check for conflicts or missing!)
    conflict_evts = [e for e in events if e.timestamp_status == "CONFLICTING"]
    missing_evts = [e for e in events if e.timestamp_status == "MISSING" and e.evidence_id]
    valid_txn_evts = [
        e for e in events if e.evidence_id in set(txn_evs) and e.timestamp_status == "VALID"
    ]
    if conflict_evts:
        conflict_ids = list(dict.fromkeys([e.evidence_id for e in conflict_evts if e.evidence_id]))
        times_desc = "; ".join(f"{e.original_timestamp}" for e in conflict_evts if e.original_timestamp)
        evaluated["transaction_timestamp"] = (
            "CONFLICTED",
            f"Transaction timestamps conflict across records ({times_desc}). Do not discard either record; review discrepancy.",
            conflict_ids,
        )
    elif valid_txn_evts:
        evaluated["transaction_timestamp"] = (
            "AVAILABLE",
            "Consistent transaction timestamp found in uploaded evidence.",
            [e.evidence_id for e in valid_txn_evts if e.evidence_id],
        )
    elif missing_evts:
        evaluated["transaction_timestamp"] = (
            "MISSING",
            "One or more evidence items lack an embedded timestamp.",
            [e.evidence_id for e in missing_evts if e.evidence_id],
        )
    else:
        evaluated["transaction_timestamp"] = (
            "MISSING",
            "No verified transaction timestamp is available yet.",
            [],
        )

    # 7. Beneficiary details
    ben_evs = ev_ids_for_types({"ACCOUNT_IDENTIFIER", "UPI_REFERENCE"})
    evaluated["beneficiary_details"] = (
        ("AVAILABLE", "Beneficiary account or UPI reference extracted.", ben_evs)
        if ben_evs
        else ("MISSING", "Beneficiary account or recipient identifier has not been captured.", [])
    )

    # 8. Banking notification / EML
    eml_evs = [f.id for f in files if f.file_format == "EML"]
    evaluated["banking_notification"] = (
        ("AVAILABLE", "Original .eml banking notification with email headers is preserved.", eml_evs)
        if eml_evs
        else ("MISSING", "No original .eml email notification with headers has been uploaded.", [])
    )

    # 9. Call record
    call_evs = [
        f.id
        for f in files
        if f.file_format == "CSV" or "call" in f.original_filename.lower()
    ]
    evaluated["call_record"] = (
        ("AVAILABLE", "Call log artifact recorded.", call_evs)
        if call_evs
        else ("MISSING", "No call log or phone contact record has been uploaded.", [])
    )

    # 10. Relationship verification
    cross_rels = [r for r in rels if r.source_node_type == "EVIDENCE" and r.target_node_type == "EVIDENCE"]
    verified_cross = [r for r in cross_rels if r.review_status in {"VERIFIED", "USER_LINKED"}]
    pending_cross = [r for r in cross_rels if r.review_status in {"AI_SUGGESTED", "UNCERTAIN"}]
    if verified_cross and not pending_cross:
        evaluated["relationship_verification"] = (
            "AVAILABLE",
            f"{len(verified_cross)} cross-evidence relationship(s) have been confirmed by the user.",
            list(dict.fromkeys([eid for r in verified_cross for eid in r.supporting_evidence_ids])),
        )
    elif cross_rels:
        evaluated["relationship_verification"] = (
            "UNVERIFIED",
            f"{len(pending_cross)} suggested cross-evidence link(s) await user review ({len(verified_cross)} confirmed so far).",
            list(dict.fromkeys([eid for r in cross_rels for eid in r.supporting_evidence_ids])),
        )
    else:
        evaluated["relationship_verification"] = (
            "NEEDS_REVIEW",
            "No cross-evidence relationships have been verified yet.",
            [],
        )

    results: List[EvidenceGap] = []
    for req in BANKING_REQUIREMENTS:
        key = req["key"]
        status_val, rationale, sup_ids = evaluated[key]
        existing = existing_gaps.get(key)
        if existing:
            # Preserve user's explicit NOT_APPLICABLE override
            if existing.status != "NOT_APPLICABLE":
                existing.status = status_val
            existing.rationale = rationale
            existing.supporting_evidence_ids = sup_ids
            existing.updated_at = utcnow()
            results.append(existing)
        else:
            gap = EvidenceGap(
                incident_id=incident_id,
                profile_name=PROFILE_BANKING,
                requirement_key=key,
                title=req["title"],
                description=req["description"],
                category=req["category"],
                status=status_val,
                recommendation=req["recommendation"],
                rationale=rationale,
                supporting_evidence_ids=sup_ids,
            )
            db.add(gap)
            results.append(gap)

    db.commit()
    for g in results:
        db.refresh(g)
    return results


def compute_gap_summary(incident_id: str, gaps: List[EvidenceGap]) -> dict:
    counts = {
        "AVAILABLE": 0,
        "MISSING": 0,
        "CONFLICTED": 0,
        "UNVERIFIED": 0,
        "NOT_APPLICABLE": 0,
        "NEEDS_REVIEW": 0,
    }
    for g in gaps:
        counts[g.status] = counts.get(g.status, 0) + 1

    applicable = len(gaps) - counts["NOT_APPLICABLE"]
    score = round((counts["AVAILABLE"] / applicable) * 100.0, 1) if applicable > 0 else 100.0
    formula = (
        f"({counts['AVAILABLE']} AVAILABLE) / "
        f"({len(gaps)} total requirements - {counts['NOT_APPLICABLE']} NOT_APPLICABLE) * 100 = {score}%"
    )
    return {
        "incident_id": incident_id,
        "profile_name": PROFILE_BANKING,
        "completeness_score": score,
        "completeness_formula": formula,
        "counts": counts,
        "gaps": gaps,
    }
