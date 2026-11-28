"""add password reset fields to users

Revision ID: d5c6e7f8a901
Revises: b17ac3e2d504
Create Date: 2026-12-07 18:56:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "d5c6e7f8a901"
down_revision: Union[str, Sequence[str], None] = "b17ac3e2d504"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(
            sa.Column("password_reset_token_hash", sa.String(length=64), nullable=True)
        )
        batch_op.add_column(
            sa.Column("password_reset_expires_at", sa.DateTime(), nullable=True)
        )


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("password_reset_expires_at")
        batch_op.drop_column("password_reset_token_hash")
