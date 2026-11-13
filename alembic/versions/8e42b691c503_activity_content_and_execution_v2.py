"""Add versioned activity content and execution state without rewriting V1.

Revision ID: 8e42b691c503
Revises: 4c8e2a901b76
"""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "8e42b691c503"
down_revision: str | None = "4c8e2a901b76"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.add_column("activities", sa.Column("code", sa.String(160), nullable=True))
    op.add_column("activities", sa.Column("version", sa.Integer(), nullable=True))
    op.add_column("activities", sa.Column("level", sa.Integer(), nullable=True))
    op.add_column("activities", sa.Column("content", postgresql.JSONB(), nullable=True))
    op.create_unique_constraint("uq_activity_code_version", "activities", ["code", "version"])
    op.create_check_constraint("ck_activity_level", "activities", "level BETWEEN 1 AND 4")
    op.create_check_constraint("ck_activity_version", "activities", "version > 0")
    op.create_check_constraint("ck_activity_versioned_metadata", "activities",
        "(code IS NULL AND version IS NULL AND level IS NULL) OR "
        "(code IS NOT NULL AND version IS NOT NULL AND level IS NOT NULL)")
    op.add_column("activity_attempts", sa.Column(
        "execution_state", postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'"),
    ))
    # Invalid legacy statuses abort the transaction instead of silently rewriting history.
    op.create_check_constraint("ck_activity_attempt_status", "activity_attempts",
        "status IN ('not_started', 'in_progress', 'completed', 'abandoned')")


def downgrade() -> None:
    op.drop_constraint("ck_activity_attempt_status", "activity_attempts", type_="check")
    op.drop_column("activity_attempts", "execution_state")
    for name in ("ck_activity_versioned_metadata", "ck_activity_version", "ck_activity_level"):
        op.drop_constraint(name, "activities", type_="check")
    op.drop_constraint("uq_activity_code_version", "activities", type_="unique")
    for name in ("content", "level", "version", "code"):
        op.drop_column("activities", name)
