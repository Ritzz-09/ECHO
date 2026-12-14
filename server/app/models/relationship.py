from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid, utcnow


class EvidenceRelationship(Base):
    __tablename__ = "evidence_relationships"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    incident_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("incidents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_node_type: Mapped[str] = mapped_column(String(32), nullable=False)  # EVIDENCE, ENTITY, EVENT
    source_node_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    target_node_type: Mapped[str] = mapped_column(String(32), nullable=False)
    target_node_id: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    relationship_type: Mapped[str] = mapped_column(String(64), nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    supporting_evidence_ids: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    review_status: Mapped[str] = mapped_column(
        String(32), default="AI_SUGGESTED", nullable=False, index=True
    )  # VERIFIED, USER_LINKED, AI_SUGGESTED, UNCERTAIN, REJECTED, CONFLICTING
    previous_review_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    generation_method: Mapped[str] = mapped_column(String(64), nullable=False)
    matching_method: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    related_entity: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    supporting_entities: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)

    incident = relationship("Incident", back_populates="relationships")
