"""add Google OAuth support to users

Revision ID: b17ac3e2d504
Revises: a92f7c1d9e40
Create Date: 2026-12-07 16:48:29

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "b17ac3e2d504"
down_revision: Union[str, Sequence[str], None] = "a92f7c1d9e40"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("google_id", sa.String(length=255), nullable=True))
        batch_op.create_index(
            op.f("ix_users_google_id"),
            ["google_id"],
            unique=True,
        )


def downgrade() -> None:
    has_google_only_users = op.get_bind().execute(
        sa.text(
            "SELECT 1 FROM users "
            "WHERE google_id IS NOT NULL "
            "AND github_id IS NULL "
            "AND password_hash IS NULL "
            "LIMIT 1"
        )
    ).first()
    if has_google_only_users:
        raise RuntimeError(
            "Cannot remove Google OAuth while Google-only accounts exist."
        )

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index(op.f("ix_users_google_id"))
        batch_op.drop_column("google_id")
