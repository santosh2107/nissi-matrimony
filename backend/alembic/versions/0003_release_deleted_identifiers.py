"""Let the contact details of a deleted account be registered again

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-22 12:00:00

"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

COLUMNS = ("phone", "email", "google_subject")


def upgrade() -> None:
    for column in COLUMNS:
        op.drop_constraint(f"uq_users_{column}", "users", type_="unique")
        op.create_index(
            f"uq_users_{column}",
            "users",
            [column],
            unique=True,
            postgresql_where=sa.text("status <> 'deletion_requested'"),
        )


def downgrade() -> None:
    """Fails if a deleted account's contact details have been registered again."""
    for column in COLUMNS:
        op.drop_index(f"uq_users_{column}", table_name="users")
        op.create_unique_constraint(f"uq_users_{column}", "users", [column])
