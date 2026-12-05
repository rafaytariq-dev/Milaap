"""Agent runs, steps, match candidates and staff-edited field tracking.

Revision ID: 0006_agents
Revises: 0005_merge
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_agents"
down_revision: str | None = "0005_merge"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

agent_name = postgresql.ENUM("intake", "verification", name="agent_name")
agent_run_status = postgresql.ENUM(
    "running", "succeeded", "escalated", "failed", "fallback", name="agent_run_status"
)
agent_step_kind = postgresql.ENUM(
    "plan", "model_output", "tool_call", "tool_result", "guard", "error", "fallback",
    name="agent_step_kind",
)
match_status = postgresql.ENUM(
    "proposed", "verifying", "verified", "rejected", "approved", "superseded",
    name="match_status",
)


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in (agent_name, agent_run_status, agent_step_kind, match_status):
        enum_type.create(bind)

    op.add_column(
        "missing_reports",
        sa.Column(
            "edited_by_staff",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
    )

    op.create_table(
        "agent_runs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("agent", postgresql.ENUM(name="agent_name", create_type=False), nullable=False),
        sa.Column("missing_report_id", sa.Uuid(), nullable=False),
        sa.Column("trigger", sa.Text(), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(name="agent_run_status", create_type=False),
            server_default="running",
            nullable=False,
        ),
        sa.Column("provider", sa.String(64)),
        sa.Column("model", sa.String(120)),
        sa.Column("tokens_in", sa.Integer(), server_default="0", nullable=False),
        sa.Column("tokens_out", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.Text()),
        sa.PrimaryKeyConstraint("id", name="pk_agent_runs"),
        sa.ForeignKeyConstraint(
            ["missing_report_id"],
            ["missing_reports.id"],
            name="fk_agent_runs_missing_report_id_missing_reports",
            ondelete="CASCADE",
        ),
    )
    op.create_index(
        "ix_agent_runs_missing_report_id_started_at",
        "agent_runs",
        ["missing_report_id", "started_at"],
    )

    op.create_table(
        "agent_steps",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("seq", sa.Integer(), nullable=False),
        sa.Column(
            "kind", postgresql.ENUM(name="agent_step_kind", create_type=False), nullable=False
        ),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column(
            "payload",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("duration_ms", sa.Integer()),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_agent_steps"),
        sa.UniqueConstraint("run_id", "seq", name="uq_agent_steps_run_id_seq"),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["agent_runs.id"],
            name="fk_agent_steps_run_id_agent_runs",
            ondelete="CASCADE",
        ),
    )

    op.create_table(
        "match_candidates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("missing_report_id", sa.Uuid(), nullable=False),
        sa.Column("found_person_id", sa.Uuid(), nullable=False),
        sa.Column("score", sa.Numeric(5, 4), nullable=False),
        sa.Column(
            "factors",
            postgresql.JSONB(),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column(
            "status",
            postgresql.ENUM(name="match_status", create_type=False),
            server_default="proposed",
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_match_candidates"),
        sa.UniqueConstraint(
            "missing_report_id",
            "found_person_id",
            name="uq_match_candidates_missing_report_id_found_person_id",
        ),
        sa.ForeignKeyConstraint(
            ["missing_report_id"],
            ["missing_reports.id"],
            name="fk_match_candidates_missing_report_id_missing_reports",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["found_person_id"],
            ["found_persons.id"],
            name="fk_match_candidates_found_person_id_found_persons",
            ondelete="CASCADE",
        ),
    )
    op.create_index("ix_match_candidates_status", "match_candidates", ["status"])


def downgrade() -> None:
    op.drop_index("ix_match_candidates_status", table_name="match_candidates")
    op.drop_table("match_candidates")
    op.drop_table("agent_steps")
    op.drop_index("ix_agent_runs_missing_report_id_started_at", table_name="agent_runs")
    op.drop_table("agent_runs")
    op.drop_column("missing_reports", "edited_by_staff")

    bind = op.get_bind()
    for enum_type in (match_status, agent_step_kind, agent_run_status, agent_name):
        enum_type.drop(bind, checkfirst=True)
