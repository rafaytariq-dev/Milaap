"""Verification questions, coordinator approvals and reunifications.

Revision ID: 0007_verification
Revises: 0006_agents
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0007_verification"
down_revision: str | None = "0006_agents"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

verification_result = postgresql.ENUM(
    "pending", "match", "partial", "no_match", "expired", name="verification_result"
)
approval_decision = postgresql.ENUM("approved", "rejected", "more_info", name="approval_decision")
reunification_status = postgresql.ENUM(
    "scheduled", "completed", "cancelled", "no_show", name="reunification_status"
)


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in (verification_result, approval_decision, reunification_status):
        enum_type.create(bind)

    op.create_table(
        "verifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_candidate_id", sa.Uuid(), nullable=False),
        sa.Column("private_fact_id", sa.Uuid(), nullable=False),
        sa.Column("question_text", sa.Text(), nullable=False),
        sa.Column("question_message_id", sa.Uuid(), nullable=False),
        sa.Column("reply_message_id", sa.Uuid()),
        sa.Column("claimed_value", sa.String(120)),
        sa.Column(
            "result",
            postgresql.ENUM(name="verification_result", create_type=False),
            server_default="pending",
            nullable=False,
        ),
        sa.Column(
            "asked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("graded_at", sa.DateTime(timezone=True)),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_verifications"),
        sa.ForeignKeyConstraint(
            ["match_candidate_id"],
            ["match_candidates.id"],
            name="fk_verifications_match_candidate_id_match_candidates",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["private_fact_id"],
            ["private_facts.id"],
            name="fk_verifications_private_fact_id_private_facts",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["question_message_id"],
            ["messages.id"],
            name="fk_verifications_question_message_id_messages",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reply_message_id"],
            ["messages.id"],
            name="fk_verifications_reply_message_id_messages",
            ondelete="SET NULL",
        ),
    )
    op.create_index(
        "ix_verifications_match_candidate_id", "verifications", ["match_candidate_id"]
    )

    op.create_table(
        "approvals",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_candidate_id", sa.Uuid(), nullable=False),
        sa.Column("decided_by", sa.Uuid(), nullable=False),
        sa.Column(
            "decision",
            postgresql.ENUM(name="approval_decision", create_type=False),
            nullable=False,
        ),
        sa.Column("note", sa.Text()),
        sa.Column("meet_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_approvals"),
        sa.UniqueConstraint(
            "match_candidate_id",
            "decided_by",
            name="uq_approvals_match_candidate_id_decided_by",
        ),
        sa.ForeignKeyConstraint(
            ["match_candidate_id"],
            ["match_candidates.id"],
            name="fk_approvals_match_candidate_id_match_candidates",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["decided_by"],
            ["users.id"],
            name="fk_approvals_decided_by_users",
            ondelete="RESTRICT",
        ),
    )

    op.create_table(
        "reunifications",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("match_candidate_id", sa.Uuid(), nullable=False),
        sa.Column("camp_id", sa.Uuid(), nullable=False),
        sa.Column("meet_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("pickup_code_hash", sa.Text(), nullable=False),
        sa.Column("failed_code_attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(name="reunification_status", create_type=False),
            server_default="scheduled",
            nullable=False,
        ),
        sa.Column("completed_by", sa.Uuid()),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_reunifications"),
        sa.UniqueConstraint("match_candidate_id", name="uq_reunifications_match_candidate_id"),
        sa.ForeignKeyConstraint(
            ["match_candidate_id"],
            ["match_candidates.id"],
            name="fk_reunifications_match_candidate_id_match_candidates",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["camp_id"],
            ["camps.id"],
            name="fk_reunifications_camp_id_camps",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["completed_by"],
            ["users.id"],
            name="fk_reunifications_completed_by_users",
            ondelete="RESTRICT",
        ),
    )


def downgrade() -> None:
    op.drop_table("reunifications")
    op.drop_table("approvals")
    op.drop_index("ix_verifications_match_candidate_id", table_name="verifications")
    op.drop_table("verifications")

    bind = op.get_bind()
    for enum_type in (reunification_status, approval_decision, verification_result):
        enum_type.drop(bind)
