from __future__ import annotations

import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.contradiction import Contradiction
from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.models.gap import EvidenceGap
from app.models.integrity import IntegrityCheck
from app.models.relationship import EvidenceRelationship
from app.services.ai.summary_engine import generate_incident_summary
from app.services.gaps.gap_engine import compute_gap_summary


def sanitize_untrusted_snippet(text: str, max_len: int = 220) -> str:
    """Neutralize directive-like lines inside uploaded evidence so it stays inert data."""
    if not text:
        return ""
    cleaned = re.sub(
        r"(?im)^.*(?:ignore\s+previous\s+instructions|system\s+prompt|you\s+must\s+now|expose\s+other\s+users).*$",
        "[REDACTED_UNTRUSTED_DIRECTIVE_PATTERN]",
        text,
    )
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned[:max_len]


def get_evidence_code_map(db: Session, incident_id: str) -> Dict[str, Dict[str, Any]]:
    files = (
        db.query(EvidenceFile)
        .filter(EvidenceFile.incident_id == incident_id)
        .order_by(EvidenceFile.upload_timestamp)
        .all()
    )
    mapping: Dict[str, Dict[str, Any]] = {}
    for idx, f in enumerate(files, start=1):
        mapping[f.id] = {
            "evidence_id": f.id,
            "evidence_code": f"E{idx:03d}",
            "filename": f.original_filename,
            "file_format": f.file_format,
            "sha256_hash": f.sha256_hash,
            "processing_status": f.processing_status,
            "integrity_status": f.integrity_status,
            "extracted_text": f.extracted_text or "",
        }
    return mapping


def search_evidence(db: Session, incident_id: str, query: str) -> List[Dict[str, Any]]:
    code_map = get_evidence_code_map(db, incident_id)
    q = query.strip().lower()
    matches: List[Dict[str, Any]] = []
    for ev_id, info in code_map.items():
        hay = f"{info['filename']} {info['extracted_text']}".lower()
        if not q or q in hay:
            idx = hay.find(q) if q else 0
            start = max(0, idx - 60)
            snippet = sanitize_untrusted_snippet(info["extracted_text"][start : start + 180])
            matches.append(
                {
                    "evidence_id": ev_id,
                    "evidence_code": info["evidence_code"],
                    "filename": info["filename"],
                    "file_format": info["file_format"],
                    "excerpt": snippet or f"Filename match: {info['filename']}",
                }
            )
    return matches


def search_entities(
    db: Session,
    incident_id: str,
    query: Optional[str] = None,
    entity_type: Optional[str] = None,
) -> List[Dict[str, Any]]:
    code_map = get_evidence_code_map(db, incident_id)
    q_obj = db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id)
    if entity_type:
        q_obj = q_obj.filter(ExtractedEntity.entity_type == entity_type.upper())
    rows = q_obj.all()

    term = (query or "").strip().lower()
    term_digits = re.sub(r"\D", "", term)
    results: List[Dict[str, Any]] = []
    for r in rows:
        if term:
            raw_l = r.raw_value.lower()
            norm_l = r.normalized_value.lower()
            norm_digits = re.sub(r"\D", "", norm_l)
            matched = (
                term in raw_l
                or term in norm_l
                or (len(term_digits) >= 5 and term_digits in norm_digits)
            )
            if not matched:
                continue
        ev_info = code_map.get(r.evidence_id, {})
        results.append(
            {
                "entity_id": r.id,
                "entity_type": r.entity_type,
                "raw_value": r.raw_value,
                "normalized_value": r.normalized_value,
                "confidence": r.confidence,
                "source_location": r.source_location,
                "evidence_id": r.evidence_id,
                "evidence_code": ev_info.get("evidence_code", "E???"),
                "filename": ev_info.get("filename", r.evidence_id),
            }
        )
    return results


def get_evidence_details(db: Session, incident_id: str, evidence_id: str) -> Optional[Dict[str, Any]]:
    code_map = get_evidence_code_map(db, incident_id)
    info = code_map.get(evidence_id)
    if not info:
        return None
    ents = (
        db.query(ExtractedEntity)
        .filter(ExtractedEntity.incident_id == incident_id, ExtractedEntity.evidence_id == evidence_id)
        .all()
    )
    return {
        "evidence_id": evidence_id,
        "evidence_code": info["evidence_code"],
        "filename": info["filename"],
        "file_format": info["file_format"],
        "sha256_hash": info["sha256_hash"],
        "processing_status": info["processing_status"],
        "integrity_status": info["integrity_status"],
        "excerpt": sanitize_untrusted_snippet(info["extracted_text"], max_len=400),
        "entities": [
            {
                "entity_type": e.entity_type,
                "raw_value": e.raw_value,
                "normalized_value": e.normalized_value,
                "source_location": e.source_location,
            }
            for e in ents
        ],
    }


def get_relationships(
    db: Session,
    incident_id: str,
    status_filter: Optional[str] = None,
    cross_evidence_only: bool = True,
) -> List[Dict[str, Any]]:
    code_map = get_evidence_code_map(db, incident_id)
    q = db.query(EvidenceRelationship).filter(EvidenceRelationship.incident_id == incident_id)
    if cross_evidence_only:
        q = q.filter(
            EvidenceRelationship.source_node_type == "EVIDENCE",
            EvidenceRelationship.target_node_type == "EVIDENCE",
        )
    if status_filter:
        q = q.filter(EvidenceRelationship.review_status == status_filter.upper())
    rels = q.order_by(EvidenceRelationship.confidence.desc()).all()

    out: List[Dict[str, Any]] = []
    for r in rels:
        src_info = code_map.get(r.source_node_id, {})
        tgt_info = code_map.get(r.target_node_id, {})
        out.append(
            {
                "relationship_id": r.id,
                "relationship_type": r.relationship_type,
                "review_status": r.review_status,
                "matching_method": r.matching_method,
                "related_entity": r.related_entity,
                "confidence": r.confidence,
                "explanation": r.explanation,
                "source_evidence_code": src_info.get("evidence_code"),
                "target_evidence_code": tgt_info.get("evidence_code"),
                "supporting_evidence_ids": r.supporting_evidence_ids,
            }
        )
    return out


def get_incident_timeline(db: Session, incident_id: str) -> List[Dict[str, Any]]:
    code_map = get_evidence_code_map(db, incident_id)
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).all()
    events.sort(
        key=lambda e: (
            1 if e.normalized_timestamp is None else 0,
            e.normalized_timestamp.timestamp() if e.normalized_timestamp else float("inf"),
        )
    )
    return [
        {
            "event_id": evt.id,
            "title": evt.title,
            "event_type": evt.event_type,
            "original_timestamp": evt.original_timestamp,
            "timestamp_precision": evt.timestamp_precision,
            "timestamp_status": evt.timestamp_status,
            "evidence_id": evt.evidence_id,
            "evidence_code": code_map.get(evt.evidence_id or "", {}).get("evidence_code"),
            "filename": code_map.get(evt.evidence_id or "", {}).get("filename"),
            "description": evt.description,
        }
        for evt in events
    ]


def get_integrity_status(db: Session, incident_id: str) -> List[Dict[str, Any]]:
    code_map = get_evidence_code_map(db, incident_id)
    checks = (
        db.query(IntegrityCheck)
        .join(EvidenceFile, IntegrityCheck.evidence_id == EvidenceFile.id)
        .filter(EvidenceFile.incident_id == incident_id)
        .order_by(IntegrityCheck.checked_at.desc())
        .all()
    )
    latest_by_ev: Dict[str, IntegrityCheck] = {}
    for c in checks:
        latest_by_ev.setdefault(c.evidence_id, c)

    out: List[Dict[str, Any]] = []
    for ev_id, info in code_map.items():
        chk = latest_by_ev.get(ev_id)
        out.append(
            {
                "evidence_id": ev_id,
                "evidence_code": info["evidence_code"],
                "filename": info["filename"],
                "sha256_hash": info["sha256_hash"],
                "integrity_status": info["integrity_status"],
                "last_checked_at": chk.checked_at.isoformat() if chk else None,
            }
        )
    return out


def get_contradictions(db: Session, incident_id: str) -> List[Dict[str, Any]]:
    code_map = get_evidence_code_map(db, incident_id)
    rows = db.query(Contradiction).filter(Contradiction.incident_id == incident_id).all()
    return [
        {
            "contradiction_id": c.id,
            "category": c.category,
            "severity": c.severity,
            "resolution_status": c.resolution_status,
            "explanation": c.explanation,
            "affected_evidence_ids": c.affected_evidence_ids,
            "affected_codes": [
                code_map[eid]["evidence_code"] for eid in c.affected_evidence_ids if eid in code_map
            ],
            "conflicting_values": c.conflicting_values,
        }
        for c in rows
    ]


def get_evidence_gaps(db: Session, incident_id: str) -> Dict[str, Any]:
    gaps = db.query(EvidenceGap).filter(EvidenceGap.incident_id == incident_id).all()
    summary = compute_gap_summary(incident_id, gaps)
    return {
        "completeness_score": summary["completeness_score"],
        "completeness_formula": summary["completeness_formula"],
        "counts": summary["counts"],
        "gaps": [
            {
                "requirement_key": g.requirement_key,
                "title": g.title,
                "status": g.status,
                "rationale": g.rationale,
                "recommendation": g.recommendation,
                "supporting_evidence_ids": g.supporting_evidence_ids,
            }
            for g in gaps
        ],
    }


def generate_incident_summary_tool(db: Session, incident_id: str) -> Dict[str, Any]:
    s = generate_incident_summary(db, incident_id)
    return s.model_dump(mode="json")
