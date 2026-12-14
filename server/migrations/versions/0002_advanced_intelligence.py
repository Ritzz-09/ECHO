"""Add advanced intelligence tables and relationship metadata

Revision ID: 0002_advanced_intelligence
Revises: 0001_initial_schema
Create Date: 2026-12-14 21:50:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_advanced_intelligence"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("evidence_relationships", sa.Column("previous_review_status", sa.String(length=32), nullable=True))
    op.add_column("evidence_relationships", sa.Column("matching_method", sa.String(length=64), nullable=True))
    op.add_column("evidence_relationships", sa.Column("related_entity", sa.String(length=255), nullable=True))
    op.add_column(
        "evidence_relationships",
        sa.Column("supporting_entities", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )

    op.create_table(
        "contradictions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("incident_id", sa.String(length=36), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("fingerprint", sa.String(length=128), nullable=False),
        sa.Column("affected_evidence_ids", sa.JSON(), nullable=False),
        sa.Column("conflicting_values", sa.JSON(), nullable=False),
        sa.Column("source_locations", sa.JSON(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("resolution_status", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_contradictions_incident_id", "contradictions", ["incident_id"])
    op.create_index("ix_contradictions_category", "contradictions", ["category"])
    op.create_index("ix_contradictions_severity", "contradictions", ["severity"])
    op.create_index("ix_contradictions_fingerprint", "contradictions", ["fingerprint"])
    op.create_index("ix_contradictions_resolution_status", "contradictions", ["resolution_status"])

    op.create_table(
        "contradiction_resolutions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("contradiction_id", sa.String(length=36), sa.ForeignKey("contradictions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("resolution_type", sa.String(length=32), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_contradiction_resolutions_contradiction_id", "contradiction_resolutions", ["contradiction_id"])

    op.create_table(
        "investigation_conversations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("incident_id", sa.String(length=36), sa.ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False),
        sa.Column("user_id", sa.String(length=36), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_conversations_incident_id", "investigation_conversations", ["incident_id"])
    op.create_index("ix_investigation_conversations_user_id", "investigation_conversations", ["user_id"])

    op.create_table(
        "investigation_messages",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("conversation_id", sa.String(length=36), sa.ForeignKey("investigation_conversations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(length=16), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("source_references", sa.JSON(), nullable=False),
        sa.Column("tool_calls_used", sa.JSON(), nullable=False),
        sa.Column("fact_separation", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_investigation_messages_conversation_id", "investigation_messages", ["conversation_id"])


def downgrade() -> None:
    op.drop_table("investigation_messages")
    op.drop_table("investigation_conversations")
    op.drop_table("contradiction_resolutions")
    op.drop_table("contradictions")
    op.drop_column("evidence_relationships", "supporting_entities")
    op.drop_column("evidence_relationships", "related_entity")
    op.drop_column("evidence_relationships", "matching_method")
    op.drop_column("evidence_relationships", "previous_review_status")
