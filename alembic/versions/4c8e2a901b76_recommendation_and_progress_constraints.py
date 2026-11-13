"""Protect recommendation idempotency and the progress percentage range.

Revision ID: 4c8e2a901b76
Revises: 11bb873e237b

Existing duplicates or invalid percentages must be reviewed before upgrading.
This migration intentionally does not delete or rewrite historical user data.
"""
from alembic import op

revision: str = "4c8e2a901b76"
down_revision: str | None = "11bb873e237b"
branch_labels: str | None = None
depends_on: str | None = None


def upgrade() -> None:
    op.create_unique_constraint(
        "uq_recommendation_result_algorithm",
        "recommendation_runs",
        ["assessment_result_id", "algorithm_version"],
    )
    op.create_check_constraint(
        "ck_activity_attempt_progress_range",
        "activity_attempts",
        "progress_percent >= 0 AND progress_percent <= 100",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_activity_attempt_progress_range", "activity_attempts", type_="check",
    )
    op.drop_constraint(
        "uq_recommendation_result_algorithm", "recommendation_runs", type_="unique",
    )
