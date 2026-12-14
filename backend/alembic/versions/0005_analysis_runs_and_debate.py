"""analysis runs, findings and debate

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-14

"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0005"
down_revision: str | None = "0004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=64), nullable=False),
        sa.Column("trigger_type", sa.String(length=20), nullable=False),
        sa.Column("assets", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("horizons", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "status", sa.String(length=20), server_default=sa.text("'queued'"), nullable=False
        ),
        sa.Column("degraded", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column(
            "degraded_reasons",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "warnings",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
        sa.Column("debate_round", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_runs")),
    )
    op.create_index(
        "uq_analysis_runs_active_key",
        "analysis_runs",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'running')"),
    )
    op.create_table(
        "agent_findings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("finding_key", sa.String(length=120), nullable=False),
        sa.Column("agent_key", sa.String(length=50), nullable=False),
        sa.Column("asset", sa.String(length=16), nullable=True),
        sa.Column("horizon", sa.String(length=10), nullable=True),
        sa.Column("direction", sa.String(length=20), nullable=False),
        sa.Column("statement_type", sa.String(length=20), nullable=False),
        sa.Column("statement", sa.Text(), nullable=False),
        sa.Column("importance", sa.String(length=20), nullable=False),
        sa.Column("confidence", sa.String(length=20), nullable=True),
        sa.Column("evidence_aliases", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("verification_status", sa.String(length=20), nullable=False),
        sa.Column("verifier_notes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["analysis_runs.id"], name=op.f("fk_agent_findings_run_id_analysis_runs")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_agent_findings")),
    )
    op.create_table(
        "debate_rounds",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("round_number", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["run_id"], ["analysis_runs.id"], name=op.f("fk_debate_rounds_run_id_analysis_runs")
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_debate_rounds")),
        sa.UniqueConstraint("run_id", "round_number", name="uq_debate_rounds_run_round"),
    )
    op.create_table(
        "debate_messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("round_id", sa.Uuid(), nullable=False),
        sa.Column("role", sa.String(length=10), nullable=False),
        sa.Column("challenge_id", sa.String(length=80), nullable=False),
        sa.Column("target_finding_id", sa.Uuid(), nullable=True),
        sa.Column("asset", sa.String(length=16), nullable=False),
        sa.Column("severity", sa.String(length=10), nullable=True),
        sa.Column("claim", sa.Text(), nullable=True),
        sa.Column("evidence_aliases", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("required_action", sa.Text(), nullable=True),
        sa.Column("outcome", sa.String(length=30), nullable=True),
        sa.Column("resolution_state", sa.String(length=20), nullable=False),
        sa.Column("limitation", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["round_id"],
            ["debate_rounds.id"],
            name=op.f("fk_debate_messages_round_id_debate_rounds"),
        ),
        sa.ForeignKeyConstraint(
            ["target_finding_id"],
            ["agent_findings.id"],
            name=op.f("fk_debate_messages_target_finding_id_agent_findings"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_debate_messages")),
    )
    # agent_runs existed before analysis_runs: drop rows that can never satisfy the FK.
    op.execute("DELETE FROM agent_runs WHERE run_id NOT IN (SELECT id FROM analysis_runs)")
    op.create_foreign_key(
        op.f("fk_agent_runs_run_id_analysis_runs"),
        "agent_runs",
        "analysis_runs",
        ["run_id"],
        ["id"],
    )


def downgrade() -> None:
    op.drop_constraint(op.f("fk_agent_runs_run_id_analysis_runs"), "agent_runs", type_="foreignkey")
    op.drop_table("debate_messages")
    op.drop_table("debate_rounds")
    op.drop_table("agent_findings")
    op.drop_index("uq_analysis_runs_active_key", table_name="analysis_runs")
    op.drop_table("analysis_runs")
