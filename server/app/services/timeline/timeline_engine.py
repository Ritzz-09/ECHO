from __future__ import annotations

import re
from collections import defaultdict
from datetime import datetime
from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.models.incident import Incident
from app.services.extraction.timestamp_utils import parse_timestamp_string


def _infer_event_type_and_title(ev: EvidenceFile) -> tuple[str, str]:
    fname = ev.original_filename.lower()
    text = (ev.extracted_text or "").lower()
    if "whatsapp" in fname or "chat" in fname or "sms" in fname or "message" in text:
        return "MESSAGE_RECEIVED", f"Message artifact: {ev.original_filename}"
    if "call" in fname or "duration" in text or ev.file_format == "CSV":
        return "CALL_RECORDED", f"Call / log record: {ev.original_filename}"
    if "receipt" in fname or "payment" in fname or "txn-" in text:
        return "TRANSACTION_RECORDED", f"Payment record: {ev.original_filename}"
    if ev.file_format == "EML" or "alert" in fname or "notification" in text:
        return "NOTIFICATION_RECEIVED", f"Email / notification: {ev.original_filename}"
    if "website" in fname or "url" in fname or "http" in text:
        return "WEBSITE_REFERENCED", f"Website record: {ev.original_filename}"
    return "EVIDENCE_RECORDED", f"Evidence artifact: {ev.original_filename}"


def reconstruct_timeline_for_incident(db: Session, incident_id: str) -> List[IncidentEvent]:
    """
    Reconstruct source-linked chronological events without inventing timestamps
    and without conflating upload_timestamp with incident occurrence time.
    Explicitly flags MISSING and CONFLICTING timestamps.
    """
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        return []

    db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).delete()

    evidence_files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.incident_id == incident_id)
        .order_by(EvidenceFile.upload_timestamp)
        .all()
    )
    entities = (
        db.query(ExtractedEntity)
        .filter(ExtractedEntity.incident_id == incident_id)
        .all()
    )
    entities_by_ev: Dict[str, List[ExtractedEntity]] = defaultdict(list)
    for ent in entities:
        entities_by_ev[ent.evidence_id].append(ent)

    created_events: List[IncidentEvent] = []

    # 1. User-reported incident date (if entered)
    if incident.incident_date and incident.incident_date.strip():
        parsed = parse_timestamp_string(incident.incident_date.strip())
        created_events.append(
            IncidentEvent(
                incident_id=incident_id,
                evidence_id=None,
                title="User-reported incident date",
                description=f"Date entered by user in incident record: {incident.incident_date}",
                event_type="USER_REPORTED_DATE",
                original_timestamp=incident.incident_date,
                normalized_timestamp=parsed.normalized,
                timezone_str=parsed.timezone_str,
                timestamp_precision=parsed.precision,
                timestamp_confidence=0.80 if parsed.normalized else 0.40,
                timestamp_status="VALID" if parsed.normalized else "MISSING",
                extraction_method="USER_INPUT",
            )
        )

    # 2. Evidence-derived events
    for ev in evidence_files:
        ev_ents = entities_by_ev.get(ev.id, [])
        ev_type, title = _infer_event_type_and_title(ev)

        # Prefer structured metadata timestamps (e.g. email Date header), then extracted TIMESTAMP, then DATE
        candidate_ts: Optional[Dict] = None
        meta_ts = (ev.extraction_metadata or {}).get("raw_timestamps") or []
        if meta_ts:
            # Prefer email header date over PDF creationDate if content has timestamp
            header_ts = [t for t in meta_ts if t.get("method") in ("EMAIL_HEADER_DATE", "EXIF_METADATA")]
            if header_ts:
                candidate_ts = header_ts[0]

        if candidate_ts is None:
            ts_ents = [e for e in ev_ents if e.entity_type == "TIMESTAMP"]
            if ts_ents:
                candidate_ts = {
                    "raw": ts_ents[0].raw_value,
                    "method": ts_ents[0].extraction_method,
                    "source_location": ts_ents[0].source_location,
                }
            else:
                date_ents = [e for e in ev_ents if e.entity_type == "DATE"]
                if date_ents:
                    candidate_ts = {
                        "raw": date_ents[0].raw_value,
                        "method": date_ents[0].extraction_method,
                        "source_location": date_ents[0].source_location,
                    }
                elif meta_ts:
                    candidate_ts = meta_ts[0]

        # Build concise grounded description
        key_highlights = []
        for etype in ("TRANSACTION_ID", "AMOUNT", "PHONE_NUMBER", "URL", "UPI_REFERENCE"):
            vals = [e.normalized_value for e in ev_ents if e.entity_type == etype]
            if vals:
                key_highlights.append(f"{etype}: {', '.join(dict.fromkeys(vals[:2]))}")
        desc_text = (
            f"Source: {ev.original_filename}. " + ("; ".join(key_highlights) if key_highlights else "No structured identifiers extracted yet.")
        )

        if candidate_ts:
            parsed = parse_timestamp_string(candidate_ts["raw"])
            status_val = "VALID" if parsed.precision != "MISSING" else "MISSING"
            created_events.append(
                IncidentEvent(
                    incident_id=incident_id,
                    evidence_id=ev.id,
                    title=title,
                    description=desc_text,
                    event_type=ev_type,
                    original_timestamp=parsed.raw,
                    normalized_timestamp=parsed.normalized,
                    timezone_str=parsed.timezone_str,
                    timestamp_precision=parsed.precision,
                    timestamp_confidence=parsed.confidence,
                    timestamp_status=status_val,
                    extraction_method=candidate_ts.get("method", "RULE"),
                )
            )
        else:
            # Missing timestamp must remain MISSING! Never use upload_timestamp.
            created_events.append(
                IncidentEvent(
                    incident_id=incident_id,
                    evidence_id=ev.id,
                    title=title,
                    description=desc_text + " (No timestamp found inside evidence content or headers.)",
                    event_type=ev_type,
                    original_timestamp=None,
                    normalized_timestamp=None,
                    timezone_str=None,
                    timestamp_precision="MISSING",
                    timestamp_confidence=0.0,
                    timestamp_status="MISSING",
                    extraction_method="NONE_FOUND",
                )
            )

    # 3. Conflict detection across events sharing the same TRANSACTION_ID
    txn_to_events: Dict[str, List[IncidentEvent]] = defaultdict(list)
    for evt in created_events:
        if not evt.evidence_id or evt.normalized_timestamp is None:
            continue
        ev_txns = {
            e.normalized_value
            for e in entities_by_ev.get(evt.evidence_id, [])
            if e.entity_type == "TRANSACTION_ID"
        }
        for txn in ev_txns:
            txn_to_events[txn].append(evt)

    for txn, evts in txn_to_events.items():
        if len(evts) < 2:
            continue
        exact_times = [e.normalized_timestamp for e in evts if e.normalized_timestamp is not None]
        if len(exact_times) >= 2:
            min_t = min(exact_times)
            max_t = max(exact_times)
            diff_seconds = abs((max_t - min_t).total_seconds())
            if diff_seconds > 120:
                group_id = f"CONFLICT-{txn}"
                for e in evts:
                    e.timestamp_status = "CONFLICTING"
                    e.timestamp_precision = "CONFLICTING"
                    e.conflict_group_id = group_id

    for evt in created_events:
        db.add(evt)

    db.commit()
    for evt in created_events:
        db.refresh(evt)
    return created_events
