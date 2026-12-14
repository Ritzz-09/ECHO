from __future__ import annotations

import json
import logging
from typing import List

import httpx
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.database.base import utcnow
from app.models.entity import ExtractedEntity
from app.models.event import IncidentEvent
from app.models.evidence import EvidenceFile
from app.models.gap import EvidenceGap
from app.models.incident import Incident
from app.models.relationship import EvidenceRelationship
from app.schemas import IncidentSummaryResponse, SummarySectionItem

logger = logging.getLogger("echo.summary")


def generate_incident_summary(db: Session, incident_id: str) -> IncidentSummaryResponse:
    incident = db.query(Incident).filter(Incident.id == incident_id).first()
    if not incident:
        raise ValueError("Incident not found")

    files = db.query(EvidenceFile).filter(EvidenceFile.incident_id == incident_id).all()
    entities = db.query(ExtractedEntity).filter(ExtractedEntity.incident_id == incident_id).all()
    events = db.query(IncidentEvent).filter(IncidentEvent.incident_id == incident_id).all()
    rels = db.query(EvidenceRelationship).filter(EvidenceRelationship.incident_id == incident_id).all()
    gaps = db.query(EvidenceGap).filter(EvidenceGap.incident_id == incident_id).all()

    ev_name_map = {f.id: f.original_filename for f in files}

    # A. EXTRACTED INFORMATION (strictly from uploaded files & extracted entities)
    extracted_items: List[SummarySectionItem] = []
    if files:
        extracted_items.append(
            SummarySectionItem(
                statement=(
                    f"{len(files)} evidence file(s) preserved in encrypted vault with recorded SHA-256 fingerprints: "
                    + ", ".join(f.original_filename for f in files)
                    + "."
                ),
                supporting_evidence_ids=[f.id for f in files],
                confidence="EXTRACTED",
            )
        )
    grouped_ents: dict[str, list[ExtractedEntity]] = {}
    for ent in entities:
        if ent.entity_type in {"DATE", "TIMESTAMP"}:
            continue
        grouped_ents.setdefault(ent.entity_type, []).append(ent)

    for etype, items in sorted(grouped_ents.items()):
        unique_vals = list(dict.fromkeys(e.normalized_value for e in items))
        ev_ids = list(dict.fromkeys(e.evidence_id for e in items))
        extracted_items.append(
            SummarySectionItem(
                statement=f"Extracted {etype.replace('_', ' ').title()}: {', '.join(unique_vals[:6])}.",
                supporting_evidence_ids=ev_ids,
                confidence="EXTRACTED",
            )
        )

    # B. USER-PROVIDED INFORMATION
    user_items: List[SummarySectionItem] = [
        SummarySectionItem(
            statement=f"Incident Title: '{incident.title}' (Category: {incident.category}).",
            confidence="USER_ENTERED",
        ),
        SummarySectionItem(
            statement=f"User Description: {incident.description}",
            confidence="USER_ENTERED",
        ),
    ]
    if incident.incident_date:
        user_items.append(
            SummarySectionItem(
                statement=f"User-reported incident date: {incident.incident_date}.",
                confidence="USER_ENTERED",
            )
        )
    if incident.notes:
        user_items.append(
            SummarySectionItem(
                statement=f"User notes: {incident.notes}",
                confidence="USER_ENTERED",
            )
        )

    # C. SYSTEM-GENERATED INTERPRETATION
    interp_items: List[SummarySectionItem] = []
    cross_rels = [
        r
        for r in rels
        if r.source_node_type == "EVIDENCE"
        and r.target_node_type == "EVIDENCE"
        and r.review_status != "REJECTED"
    ]
    for r in cross_rels:
        interp_items.append(
            SummarySectionItem(
                statement=f"[{r.review_status} | {int(r.confidence * 100)}%] {r.explanation}",
                supporting_evidence_ids=r.supporting_evidence_ids,
                confidence=r.review_status,
            )
        )
    if not interp_items:
        interp_items.append(
            SummarySectionItem(
                statement="No cross-evidence relationships have been generated yet.",
                confidence="NONE",
            )
        )

    # D. UNRESOLVED INFORMATION
    unresolved_items: List[SummarySectionItem] = []
    for evt in events:
        if evt.timestamp_status == "CONFLICTING":
            fn = ev_name_map.get(evt.evidence_id or "", "Unknown source")
            unresolved_items.append(
                SummarySectionItem(
                    statement=(
                        f"Conflicting timestamp in '{fn}': '{evt.original_timestamp}' "
                        f"(conflict group {evt.conflict_group_id})."
                    ),
                    supporting_evidence_ids=[evt.evidence_id] if evt.evidence_id else [],
                    confidence="CONFLICTING",
                )
            )
        elif evt.timestamp_status == "MISSING" and evt.evidence_id:
            fn = ev_name_map.get(evt.evidence_id, "Unknown source")
            unresolved_items.append(
                SummarySectionItem(
                    statement=f"Missing timestamp: '{fn}' has no embedded event timestamp.",
                    supporting_evidence_ids=[evt.evidence_id],
                    confidence="MISSING",
                )
            )

    for g in gaps:
        if g.status in {"MISSING", "CONFLICTED", "UNVERIFIED", "NEEDS_REVIEW"}:
            unresolved_items.append(
                SummarySectionItem(
                    statement=f"[{g.status}] {g.title}: {g.rationale or g.description}",
                    supporting_evidence_ids=g.supporting_evidence_ids,
                    confidence=g.status,
                )
            )

    settings = get_settings()
    llm_used = False
    mode_label = "Deterministic Rule-Based Summary (No External LLM Configured)"

    # Optional LLM wording refinement when API key is configured (never fabricates facts)
    if settings.llm_api_key.strip():
        try:
            prompt_payload = {
                "extracted": [i.model_dump() for i in extracted_items],
                "user_provided": [i.model_dump() for i in user_items],
                "system_interpretation": [i.model_dump() for i in interp_items],
                "unresolved": [i.model_dump() for i in unresolved_items],
            }
            resp = httpx.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.llm_api_key.strip()}"},
                json={
                    "model": settings.llm_model,
                    "temperature": 0.1,
                    "messages": [
                        {
                            "role": "system",
                            "content": (
                                "You are a digital forensics assistant. Rephrase the provided JSON summary items "
                                "for clarity without adding any new facts, accusations, names, or timestamps. "
                                "Keep supporting_evidence_ids identical and return valid JSON with the same 4 keys."
                            ),
                        },
                        {"role": "user", "content": json.dumps(prompt_payload)},
                    ],
                },
                timeout=12.0,
            )
            if resp.status_code == 200:
                content = resp.json()["choices"][0]["message"]["content"]
                parsed = json.loads(content)
                if all(k in parsed for k in ("extracted", "user_provided", "system_interpretation", "unresolved")):
                    extracted_items = [SummarySectionItem(**x) for x in parsed["extracted"]]
                    user_items = [SummarySectionItem(**x) for x in parsed["user_provided"]]
                    interp_items = [SummarySectionItem(**x) for x in parsed["system_interpretation"]]
                    unresolved_items = [SummarySectionItem(**x) for x in parsed["unresolved"]]
                    llm_used = True
                    mode_label = f"AI-Assisted Summary ({settings.llm_model})"
        except Exception as exc:
            logger.warning("Optional LLM refinement skipped due to error: %s", type(exc).__name__)

    return IncidentSummaryResponse(
        incident_id=incident_id,
        ai_assisted=True,
        llm_used=llm_used,
        mode_label=mode_label,
        generated_at=utcnow(),
        extracted_information=extracted_items,
        user_provided_information=user_items,
        system_generated_interpretation=interp_items,
        unresolved_information=unresolved_items,
        disclaimer=(
            "This summary separates directly extracted artifacts, user statements, system-proposed links, "
            "and unresolved gaps. AI-suggested connections are not established facts, and this output is not "
            "a legal certification or court-admissible determination."
        ),
    )
