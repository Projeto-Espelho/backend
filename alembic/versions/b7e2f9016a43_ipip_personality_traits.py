"""Add IPIP traits without modifying historical assessments or results.

Revision ID: b7e2f9016a43
Revises: 8e42b691c503
"""
from alembic import op
import sqlalchemy as sa

revision = "b7e2f9016a43"
down_revision = "8e42b691c503"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "personality_traits",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("code", sa.String(80), nullable=False, unique=True),
        sa.Column("name", sa.String(120), nullable=False, unique=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_table(
        "question_traits",
        sa.Column("question_id", sa.Uuid(), sa.ForeignKey("questions.id"), primary_key=True),
        sa.Column("trait_id", sa.Uuid(), sa.ForeignKey("personality_traits.id"), nullable=False),
        sa.Column("weight", sa.Numeric(10, 4), nullable=False),
        sa.Column("reverse_keyed", sa.Boolean(), nullable=False),
        sa.CheckConstraint("weight = 1", name="ck_question_trait_unit_weight"),
    )
    op.create_index("ix_question_traits_trait_id", "question_traits", ["trait_id"])
    op.create_table(
        "assessment_trait_scores",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("assessment_result_id", sa.Uuid(), sa.ForeignKey("assessment_results.id"), nullable=False),
        sa.Column("trait_id", sa.Uuid(), sa.ForeignKey("personality_traits.id"), nullable=False),
        sa.Column("raw_score", sa.Numeric(10, 4), nullable=False),
        sa.Column("normalized_score", sa.Numeric(10, 2), nullable=False),
        sa.Column("centered_score", sa.Numeric(10, 4), nullable=False),
        sa.UniqueConstraint("assessment_result_id", "trait_id", name="uq_result_trait"),
        sa.CheckConstraint("raw_score BETWEEN 10 AND 50", name="ck_trait_raw_range"),
        sa.CheckConstraint("normalized_score BETWEEN 0 AND 100", name="ck_trait_normalized_range"),
        sa.CheckConstraint("centered_score BETWEEN -1 AND 1", name="ck_trait_centered_range"),
    )
    op.create_index("ix_assessment_trait_scores_assessment_result_id", "assessment_trait_scores", ["assessment_result_id"])
    op.create_index("ix_assessment_trait_scores_trait_id", "assessment_trait_scores", ["trait_id"])


def downgrade() -> None:
    op.drop_table("assessment_trait_scores")
    op.drop_table("question_traits")
    op.drop_table("personality_traits")
