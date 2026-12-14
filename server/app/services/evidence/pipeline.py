from __future__ import annotations

import logging
from typing import Optional

from sqlalchemy.orm import Session

from app.database.base import utcnow
from app.database.session import SessionLocal
from app.models.entity import ExtractedEntity
from app.models.evidence import EvidenceFile
from app.models.incident import Incident
from app.services.audit_service import record_audit_event
from app.services.evidence.processors import run_processor
from app.services.extraction.entity_extractor import extract_entities_from_output
from app.services.integrity.vault_service import decrypt_evidence_bytes

logger = logging.getLogger("echo.pipeline")


def process_evidence_file(
    db: Session,
    evidence: EvidenceFile,
    actor_user_id: str,
    run_intelligence: bool = True,
) -> EvidenceFile:
    """
    Decrypt a working copy in memory (preserving encrypted original),
    extract text/metadata, extract & normalize entities, and optionally trigger
    timeline, graph, and gap intelligence updates.
    """
    evidence.processing_status = "PROCESSING"
    evidence.processing_error = None
    db.flush()

    try:
        raw_bytes = decrypt_evidence_bytes(evidence)
        output = run_processor(evidence.file_format, raw_bytes)

        evidence.extracted_text = output.full_text
        meta = dict(output.metadata or {})
        if output.raw_timestamps:
            meta["raw_timestamps"] = output.raw_timestamps
        if output.partial_warnings:
            meta["warnings"] = output.partial_warnings
        evidence.extraction_metadata = meta

        # Replace previous extracted entities for this evidence if re-processed
        db.query(ExtractedEntity).filter(ExtractedEntity.evidence_id == evidence.id).delete()

        candidates = extract_entities_from_output(output)
        for cand in candidates:
            db.add(
                ExtractedEntity(
                    incident_id=evidence.incident_id,
                    evidence_id=evidence.id,
                    entity_type=cand.entity_type,
                    raw_value=cand.raw_value,
                    normalized_value=cand.normalized_value,
                    confidence=cand.confidence,
                    extraction_method=cand.extraction_method,
                    source_location=cand.source_location,
                    needs_review=cand.needs_review,
                )
            )

        if output.partial_warnings and not output.full_text:
            evidence.processing_status = "PARTIALLY_PROCESSED"
            evidence.extraction_status = "PARTIAL"
            evidence.processing_error = "; ".join(output.partial_warnings)
        elif output.partial_warnings:
            evidence.processing_status = "PARTIALLY_PROCESSED"
            evidence.extraction_status = "PARTIAL"
            evidence.processing_error = "; ".join(output.partial_warnings)
        else:
            evidence.processing_status = "PROCESSED"
            evidence.extraction_status = "COMPLETED"

        incident = db.query(Incident).filter(Incident.id == evidence.incident_id).first()
        if incident:
            incident.updated_at = utcnow()

        record_audit_event(
            db,
            user_id=actor_user_id,
            incident_id=evidence.incident_id,
            action="EVIDENCE_PROCESSED",
            resource_type="EVIDENCE_FILE",
            resource_id=evidence.id,
            details={
                "status": evidence.processing_status,
                "entity_count": len(candidates),
            },
        )
        db.commit()
        db.refresh(evidence)

        if run_intelligence:
            _run_intelligence_hooks(db, evidence.incident_id)

        return evidence

    except Exception as exc:
        logger.exception("Processing failed for evidence %s", evidence.id)
        db.rollback()
        ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence.id).first()
        if ev:
            ev.processing_status = "FAILED"
            ev.extraction_status = "FAILED"
            ev.processing_error = str(exc)
            record_audit_event(
                db,
                user_id=actor_user_id,
                incident_id=ev.incident_id,
                action="EVIDENCE_PROCESSING_FAILED",
                resource_type="EVIDENCE_FILE",
                resource_id=ev.id,
                details={"error": str(exc)},
            )
            db.commit()
            db.refresh(ev)
            return ev
        raise


def process_evidence_background(evidence_id: str, actor_user_id: str) -> None:
    db = SessionLocal()
    try:
        ev = db.query(EvidenceFile).filter(EvidenceFile.id == evidence_id).first()
        if ev:
            process_evidence_file(db, ev, actor_user_id=actor_user_id, run_intelligence=True)
    finally:
        db.close()


def _run_intelligence_hooks(db: Session, incident_id: str) -> None:
    try:
        from app.services.timeline.timeline_engine import reconstruct_timeline_for_incident
        from app.services.contradiction_engine.contradiction_service import (
            detect_contradictions_for_incident,
        )
        from app.services.graph.graph_engine import rebuild_graph_for_incident
        from app.services.gaps.gap_engine import analyze_gaps_for_incident

        reconstruct_timeline_for_incident(db, incident_id)
        detect_contradictions_for_incident(db, incident_id)
        rebuild_graph_for_incident(db, incident_id)
        analyze_gaps_for_incident(db, incident_id)
    except ImportError:
        # Fallback if optional module not present
        pass
