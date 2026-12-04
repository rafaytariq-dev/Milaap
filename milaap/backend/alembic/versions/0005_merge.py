"""Merge registry and messaging migration branches.

Revision ID: 0005_merge
Revises: 0003_registry, 0004_messaging
"""

from collections.abc import Sequence

revision: str = "0005_merge"
down_revision: tuple[str, str] = ("0003_registry", "0004_messaging")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
