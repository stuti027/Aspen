"""add GitHub OAuth support to users

Revision ID: a92f7c1d9e40
Revises: 825a4e213bb7
Create Date: 2026-12-07 16:12:02

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a92f7c1d9e40"
down_revision: Union[str, Sequence[str], None] = "825a4e213bb7"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.alter_column(
            "password_hash",
            existing_type=sa.String(length=255),
            nullable=True,
        )
        batch_op.add_column(sa.Column("github_id", sa.BigInteger(), nullable=True))
        batch_op.create_index(
            op.f("ix_users_github_id"),
            ["github_id"],
            unique=True,
        )


def downgrade() -> None:
    has_github_only_users = op.get_bind().execute(
        sa.text("SELECT 1 FROM users WHERE password_hash IS NULL LIMIT 1")
    ).first()
    if has_github_only_users:
        raise RuntimeError(
            "Cannot remove GitHub OAuth while passwordless GitHub accounts exist."
        )

    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_index(op.f("ix_users_github_id"))
        batch_op.drop_column("github_id")
        batch_op.alter_column(
            "password_hash",
            existing_type=sa.String(length=255),
            nullable=False,
        )
