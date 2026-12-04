"""Messaging, cases and durable jobs.

Revision ID: 0004_messaging
Revises: 0002_kernel
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_messaging"
down_revision: str | None = "0002_kernel"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

case_source = postgresql.ENUM("sms", "desk", name="case_source")
case_status = postgresql.ENUM(
    "received", "needs_info", "searching", "no_match_watching", "candidate_found",
    "verifying", "awaiting_approval", "reunification_sent", "reunited", "escalated",
    "closed", name="case_status"
)
message_direction = postgresql.ENUM("in", "out", name="message_direction")
message_purpose = postgresql.ENUM(
    "intake", "followup", "verification", "reunification", "confirm", "ack", "manual",
    "other", name="message_purpose"
)
message_status = postgresql.ENUM(
    "received", "queued", "sent", "delivered", "failed", name="message_status"
)
message_channel = postgresql.ENUM("gateway", "test", name="message_channel")
job_status = postgresql.ENUM("queued", "running", "succeeded", "failed", "dead", name="job_status")


def _timestamps() -> list[sa.Column[object]]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    bind = op.get_bind()
    for enum_type in (case_source, case_status, message_direction, message_purpose,
                      message_status, message_channel, job_status):
        enum_type.create(bind)
    op.execute("CREATE SEQUENCE case_no_seq START 1")
    op.execute("""
        CREATE FUNCTION case_next_no() RETURNS text LANGUAGE sql VOLATILE AS $$
          SELECT 'MLP-' || lpad(n::text, greatest(4, length(n::text)), '0')
          FROM (SELECT nextval('case_no_seq') AS n) value
        $$
    """)
    op.create_table(
        "contacts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("phone_hash", sa.String(64), nullable=False),
        sa.Column("phone_enc", sa.Text(), nullable=False),
        sa.Column("phone_last4", sa.String(4), nullable=False),
        sa.Column("language_pref", sa.String(16), server_default="ur-roman", nullable=False),
        sa.Column("opted_out", sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_contacts"),
        sa.UniqueConstraint("phone_hash", name="uq_contacts_phone_hash"),
    )
    op.create_table(
        "missing_reports",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("case_no", sa.String(20), server_default=sa.text("case_next_no()"), nullable=False),
        sa.Column("contact_id", sa.Uuid(), nullable=False),
        sa.Column("source", postgresql.ENUM(name="case_source", create_type=False), nullable=False),
        sa.Column("status", postgresql.ENUM(name="case_status", create_type=False), server_default="received", nullable=False),
        sa.Column("name", sa.String(120)),
        sa.Column("name_variants", postgresql.ARRAY(sa.Text()), server_default=sa.text("'{}'"), nullable=False),
        sa.Column("age_years", sa.Integer()),
        sa.Column("sex", postgresql.ENUM(name="person_sex", create_type=False), server_default="unknown", nullable=False),
        sa.Column("origin_village", sa.String(120)), sa.Column("origin_district", sa.String(120)),
        sa.Column("last_seen_place", sa.String(240)), sa.Column("last_seen_at", sa.DateTime(timezone=True)),
        sa.Column("clothing", sa.Text()), sa.Column("marks", sa.Text()), sa.Column("raw_text", sa.Text()),
        sa.Column("extraction_confidence", sa.Float()),
        sa.Column("followups_asked", sa.Integer(), server_default="0", nullable=False),
        sa.Column("created_by", sa.Uuid()), sa.Column("closed_reason", sa.Text()),
        sa.Column("closed_at", sa.DateTime(timezone=True)), sa.Column("expires_at", sa.DateTime(timezone=True)),
        *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_missing_reports"),
        sa.UniqueConstraint("case_no", name="uq_missing_reports_case_no"),
        sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"], name="fk_missing_reports_contact_id_contacts"),
        sa.ForeignKeyConstraint(["created_by"], ["users.id"], name="fk_missing_reports_created_by_users"),
        sa.CheckConstraint("age_years BETWEEN 0 AND 120", name="ck_missing_reports_age_range"),
    )
    op.execute("ALTER SEQUENCE case_no_seq OWNED BY missing_reports.case_no")
    op.create_index("ix_missing_reports_status", "missing_reports", ["status"])
    op.create_index("ix_missing_reports_contact_id", "missing_reports", ["contact_id"])
    op.create_index("ix_missing_reports_name_trgm", "missing_reports", ["name"], postgresql_using="gin", postgresql_ops={"name": "gin_trgm_ops"})
    op.create_table(
        "messages",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("direction", postgresql.ENUM(name="message_direction", create_type=False), nullable=False),
        sa.Column("contact_id", sa.Uuid(), nullable=False), sa.Column("missing_report_id", sa.Uuid()),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("purpose", postgresql.ENUM(name="message_purpose", create_type=False), nullable=False),
        sa.Column("status", postgresql.ENUM(name="message_status", create_type=False), nullable=False),
        sa.Column("channel", postgresql.ENUM(name="message_channel", create_type=False), nullable=False),
        sa.Column("gateway_message_id", sa.String(100)), sa.Column("error", sa.Text()),
        sa.Column("sent_by_user_id", sa.Uuid()), *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_messages"),
        sa.UniqueConstraint("gateway_message_id", name="uq_messages_gateway_message_id"),
        sa.ForeignKeyConstraint(["contact_id"], ["contacts.id"], name="fk_messages_contact_id_contacts"),
        sa.ForeignKeyConstraint(["missing_report_id"], ["missing_reports.id"], name="fk_messages_missing_report_id_missing_reports"),
        sa.ForeignKeyConstraint(["sent_by_user_id"], ["users.id"], name="fk_messages_sent_by_user_id_users"),
    )
    op.create_index("ix_messages_report_created", "messages", ["missing_report_id", "created_at"])
    op.create_table(
        "jobs",
        sa.Column("id", sa.Uuid(), nullable=False), sa.Column("type", sa.String(100), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("status", postgresql.ENUM(name="job_status", create_type=False), server_default="queued", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default="0", nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("run_after", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("locked_at", sa.DateTime(timezone=True)), sa.Column("locked_by", sa.String(120)),
        sa.Column("last_error", sa.Text()), *_timestamps(),
        sa.PrimaryKeyConstraint("id", name="pk_jobs"),
    )
    op.create_index("ix_jobs_status_run_after", "jobs", ["status", "run_after"])


def downgrade() -> None:
    op.drop_index("ix_jobs_status_run_after", table_name="jobs"); op.drop_table("jobs")
    op.drop_index("ix_messages_report_created", table_name="messages"); op.drop_table("messages")
    op.drop_index("ix_missing_reports_name_trgm", table_name="missing_reports")
    op.drop_index("ix_missing_reports_contact_id", table_name="missing_reports")
    op.drop_index("ix_missing_reports_status", table_name="missing_reports")
    op.drop_table("missing_reports"); op.execute("DROP FUNCTION case_next_no()")
    op.execute("DROP SEQUENCE IF EXISTS case_no_seq"); op.drop_table("contacts")
    bind = op.get_bind()
    for enum_type in (job_status, message_channel, message_status, message_purpose,
                      message_direction, case_status, case_source):
        enum_type.drop(bind)
