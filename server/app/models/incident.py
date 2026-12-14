from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid, utcnow


class Incident(Base):
    __tablename__ = "incidents"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    category: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    incident_date: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )

    owner = relationship("User", back_populates="incidents")
    evidence_files: Mapped[List["EvidenceFile"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    extracted_entities: Mapped[List["ExtractedEntity"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    events: Mapped[List["IncidentEvent"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    relationships: Mapped[List["EvidenceRelationship"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    gaps: Mapped[List["EvidenceGap"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    report_exports: Mapped[List["ReportExport"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    contradictions: Mapped[List["Contradiction"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
    conversations: Mapped[List["InvestigationConversation"]] = relationship(
        back_populates="incident", cascade="all, delete-orphan"
    )
