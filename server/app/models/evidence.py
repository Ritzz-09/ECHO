from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, generate_uuid, utcnow


class EvidenceFile(Base):
    __tablename__ = "evidence_files"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    incident_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("incidents.id", ondelete="CASCADE"), index=True, nullable=False
    )
    uploaded_by: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False
    )
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_format: Mapped[str] = mapped_column(String(20), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    storage_path: Mapped[str] = mapped_column(String(512), nullable=False)
    upload_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    processing_status: Mapped[str] = mapped_column(
        String(32), default="UPLOADED", nullable=False, index=True
    )
    extraction_status: Mapped[str] = mapped_column(
        String(32), default="PENDING", nullable=False
    )
    integrity_status: Mapped[str] = mapped_column(
        String(32), default="RECORDED", nullable=False
    )
    processing_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extracted_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extraction_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    encrypted_payload: Mapped[Optional[bytes]] = mapped_column(LargeBinary, nullable=True)

    incident = relationship("Incident", back_populates="evidence_files")
    entities: Mapped[List["ExtractedEntity"]] = relationship(
        back_populates="evidence", cascade="all, delete-orphan"
    )
    events: Mapped[List["IncidentEvent"]] = relationship(
        back_populates="evidence", cascade="all, delete-orphan"
    )
    integrity_checks: Mapped[List["IntegrityCheck"]] = relationship(
        back_populates="evidence", cascade="all, delete-orphan"
    )
