from __future__ import annotations

from datetime import datetime
from typing import Optional

from sqlalchemy import DateTime, Float, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid, utcnow


class IncidentEvent(Base):
    __tablename__ = "incident_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    incident_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("incidents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    evidence_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("evidence_files.id", ondelete="CASCADE"), index=True, nullable=True
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    event_type: Mapped[str] = mapped_column(String(64), default="EVIDENCE_EVENT", nullable=False)
    original_timestamp: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    normalized_timestamp: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True), nullable=True, index=True
    )
    timezone_str: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    timestamp_precision: Mapped[str] = mapped_column(
        String(32), default="MISSING", nullable=False
    )  # EXACT, APPROXIMATE, DATE_ONLY, MISSING, CONFLICTING
    timestamp_confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    timestamp_status: Mapped[str] = mapped_column(
        String(32), default="MISSING", nullable=False
    )  # VALID, MISSING, CONFLICTING
    extraction_method: Mapped[str] = mapped_column(String(64), default="RULE", nullable=False)
    conflict_group_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    incident = relationship("Incident", back_populates="events")
    evidence = relationship("EvidenceFile", back_populates="events")
