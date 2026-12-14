"""output tables and the append-only application role

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-14

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

APP_ROLE = "macro_edge_app"


def upgrade() -> None:
    op.create_table(
        "macro_assessments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("asset", sa.String(length=16), nullable=False),
        sa.Column("horizon", sa.String(length=10), nullable=False),
        sa.Column("direction", sa.String(length=20), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("supporting_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "contradictory_evidence", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column(
            "unresolved_disagreements", postgresql.JSONB(astext_type=sa.Text()), nullable=False
        ),
        sa.Column("factor_checks", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("strategist_output", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("validation_errors", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("supersedes_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["analysis_runs.id"], name=op.f("fk_macro_assessments_run_id_analysis_runs")
        ),
        sa.ForeignKeyConstraint(
            ["supersedes_id"],
            ["macro_assessments.id"],
            name=op.f("fk_macro_assessments_supersedes_id_macro_assessments"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_macro_assessments")),
    )
    op.create_table(
        "market_scenarios",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("scenario_type", sa.String(length=10), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=False),
        sa.Column("conditions", sa.Text(), nullable=False),
        sa.Column("confirmation", sa.Text(), nullable=False),
        sa.Column("invalidation", sa.Text(), nullable=False),
        sa.Column("evidence_aliases", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["macro_assessments.id"],
            name=op.f("fk_market_scenarios_assessment_id_macro_assessments"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_market_scenarios")),
        sa.UniqueConstraint(
            "assessment_id", "scenario_type", name="uq_market_scenarios_assessment_type"
        ),
    )
    op.create_table(
        "assessment_outcomes",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("assessment_id", sa.Uuid(), nullable=False),
        sa.Column("horizon_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("realized_move", sa.Numeric(precision=20, scale=8), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["assessment_id"],
            ["macro_assessments.id"],
            name=op.f("fk_assessment_outcomes_assessment_id_macro_assessments"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_assessment_outcomes")),
    )
    # The application role can only append and read output rows.
    op.execute(
        f"""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = '{APP_ROLE}') THEN
                CREATE ROLE {APP_ROLE} NOLOGIN;
            END IF;
        END
        $$;
        """
    )
    op.execute(f"GRANT {APP_ROLE} TO CURRENT_USER")
    op.execute(f"GRANT USAGE ON SCHEMA public TO {APP_ROLE}")
    op.execute(
        f"GRANT SELECT, INSERT ON macro_assessments, market_scenarios, assessment_outcomes "
        f"TO {APP_ROLE}"
    )


def downgrade() -> None:
    # The role is cluster-wide and may be used by another database: keep it,
    # only revoke what this schema granted (the tables are dropped below).
    op.execute(
        f"REVOKE ALL ON macro_assessments, market_scenarios, assessment_outcomes FROM {APP_ROLE}"
    )
    op.drop_table("assessment_outcomes")
    op.drop_table("market_scenarios")
    op.drop_table("macro_assessments")
