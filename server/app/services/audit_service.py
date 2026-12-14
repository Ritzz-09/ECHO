from __future__ import annotations

import hashlib
import json
from typing import Any, Dict, Optional

from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.database.base import generate_uuid, utcnow
from app.models.audit import AuditLog


GENESIS_HASH = "0" * 64


def record_audit_event(
    db: Session,
    *,
    user_id: str,
    action: str,
    resource_type: str,
    resource_id: str,
    incident_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    """Append a hash-linked audit record (not claimed as tamper-proof blockchain)."""
    last_entry = db.query(AuditLog).order_by(desc(AuditLog.timestamp), desc(AuditLog.id)).first()
    prev_hash = last_entry.record_hash if last_entry else GENESIS_HASH

    log_id = generate_uuid()
    ts = utcnow()
    canonical_payload = json.dumps(
        {
            "id": log_id,
            "user_id": user_id,
            "incident_id": incident_id,
            "action": action,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "details": details or {},
            "timestamp": ts.isoformat(),
            "previous_record_hash": prev_hash,
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    rec_hash = hashlib.sha256(canonical_payload.encode("utf-8")).hexdigest()

    entry = AuditLog(
        id=log_id,
        user_id=user_id,
        incident_id=incident_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details,
        timestamp=ts,
        previous_record_hash=prev_hash,
        record_hash=rec_hash,
    )
    db.add(entry)
    db.flush()
    return entry
