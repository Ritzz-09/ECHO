"""Add database-backed payload columns for stateless cloud deployments

Revision ID: 0003_stateless_blob_payloads
Revises: 0002_advanced_intelligence
Create Date: 2026-12-14 22:20:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0003_stateless_blob_payloads"
down_revision: Union[str, None] = "0002_advanced_intelligence"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("evidence_files", sa.Column("encrypted_payload", sa.LargeBinary(), nullable=True))
    op.add_column("report_exports", sa.Column("report_payload", sa.LargeBinary(), nullable=True))


def downgrade() -> None:
    op.drop_column("report_exports", "report_payload")
    op.drop_column("evidence_files", "encrypted_payload")
