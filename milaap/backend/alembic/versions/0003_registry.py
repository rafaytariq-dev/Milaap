"""Registry: found persons and their private facts.

Reference numbers ``FP-0001`` come from the sequence ``found_person_ref_seq`` through the
function ``found_person_next_ref()`` (the column default), so concurrent registrations never
share a number. Numbers widen beyond four digits instead of being truncated.

Revision ID: 0003_registry
Revises: 0002_kernel
Create Date: 2026-12-05
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_registry"
down_revision: str | None = "0002_kernel"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

found_status = postgresql.ENUM("in_care", "reunited", "transferred", name="found_status")


def upgrade() -> None:
    found_status.create(op.get_bind())
    op.execute("CREATE SEQUENCE found_person_ref_seq START 1")
    op.execute(
        """
        CREATE FUNCTION found_person_next_ref() RETURNS text
        LANGUAGE sql VOLATILE AS $$
            SELECT 'FP-' || lpad(n::text, greatest(4, length(n::text)), '0')
            FROM (SELECT nextval('found_person_ref_seq') AS n) AS next_value
        $$
        """
    )

    op.create_table(
        "found_persons",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column(
            "ref_no",
            sa.String(20),
            server_default=sa.text("found_person_next_ref()"),
            nullable=False,
        ),
        sa.Column("camp_id", sa.Uuid(), nullable=False),
        sa.Column("registered_by", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(120), nullable=True),
        sa.Column(
            "name_variants",
            postgresql.ARRAY(sa.Text()),
            server_default=sa.text("'{}'"),
            nullable=False,
        ),
        sa.Column("approx_age", sa.Integer(), nullable=True),
        sa.Column("age_is_estimate", sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column("sex", postgresql.ENUM(name="person_sex", create_type=False), nullable=False),
        sa.Column("stated_village", sa.String(120), nullable=True),
        sa.Column("stated_district", sa.String(120), nullable=True),
        sa.Column("clothing", sa.String(500), nullable=True),
        sa.Column("marks", sa.String(500), nullable=True),
        sa.Column("notes", sa.String(500), nullable=True),
        sa.Column("is_minor", sa.Boolean(), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(name="found_status", create_type=False),
            server_default="in_care",
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_found_persons"),
        sa.UniqueConstraint("ref_no", name="uq_found_persons_ref_no"),
        sa.ForeignKeyConstraint(
            ["camp_id"], ["camps.id"], name="fk_found_persons_camp_id_camps", ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["registered_by"],
            ["users.id"],
            name="fk_found_persons_registered_by_users",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "approx_age BETWEEN 0 AND 100", name="ck_found_persons_approx_age_range"
        ),
    )
    op.execute("ALTER SEQUENCE found_person_ref_seq OWNED BY found_persons.ref_no")
    op.create_index("ix_found_persons_camp_id_status", "found_persons", ["camp_id", "status"])
    op.create_index(
        "ix_found_persons_name_trgm",
        "found_persons",
        ["name"],
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
    )
    op.create_index(
        "ix_found_persons_name_variants",
        "found_persons",
        ["name_variants"],
        postgresql_using="gin",
    )

    op.create_table(
        "private_facts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("found_person_id", sa.Uuid(), nullable=False),
        sa.Column("topic", sa.String(120), nullable=False),
        sa.Column("answer_enc", sa.Text(), nullable=False),
        sa.Column("answer_key", sa.Text(), nullable=False),
        sa.Column("created_by", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.PrimaryKeyConstraint("id", name="pk_private_facts"),
        sa.ForeignKeyConstraint(
            ["found_person_id"],
            ["found_persons.id"],
            name="fk_private_facts_found_person_id_found_persons",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name="fk_private_facts_created_by_users",
            ondelete="RESTRICT",
        ),
    )
    op.create_index("ix_private_facts_found_person_id", "private_facts", ["found_person_id"])


def downgrade() -> None:
    op.drop_index("ix_private_facts_found_person_id", table_name="private_facts")
    op.drop_table("private_facts")
    op.drop_index("ix_found_persons_name_variants", table_name="found_persons")
    op.drop_index("ix_found_persons_name_trgm", table_name="found_persons")
    op.drop_index("ix_found_persons_camp_id_status", table_name="found_persons")
    # Dropping the table drops the sequence it owns; the default function goes after it.
    op.drop_table("found_persons")
    op.execute("DROP FUNCTION found_person_next_ref()")
    op.execute("DROP SEQUENCE IF EXISTS found_person_ref_seq")
    found_status.drop(op.get_bind())
