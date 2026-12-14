from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List

from sqlalchemy import DateTime, Float, ForeignKey, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid, utcnow


class Contradiction(Base):
    __tablename__ = "contradictions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    incident_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("incidents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    category: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, index=True)  # HIGH, MEDIUM, LOW
    confidence: Mapped[float] = mapped_column(Float, default=0.8, nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    affected_evidence_ids: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    conflicting_values: Mapped[List[Dict[str, Any]]] = mapped_column(JSON, default=list, nullable=False)
    source_locations: Mapped[List[str]] = mapped_column(JSON, default=list, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_status: Mapped[str] = mapped_column(
        String(32), default="UNRESOLVED", nullable=False, index=True
    )  # UNRESOLVED, RESOLVED, EXPLAINED, FALSE_POSITIVE
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    incident = relationship("Incident", back_populates="contradictions")
    resolutions: Mapped[List["ContradictionResolution"]] = relationship(
        back_populates="contradiction", cascade="all, delete-orphan", order_by="ContradictionResolution.created_at"
    )


class ContradictionResolution(Base):
    __tablename__ = "contradiction_resolutions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    contradiction_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("contradictions.id", ondelete="CASCADE"), index=True, nullable=False
    )
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    resolution_type: Mapped[str] = mapped_column(String(32), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )

    contradiction = relationship("Contradiction", back_populates="resolutions")
