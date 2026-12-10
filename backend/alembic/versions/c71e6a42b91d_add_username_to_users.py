"""add username to users

Revision ID: c71e6a42b91d
Revises: 317390a23b38
Create Date: 2026-12-08 11:15:00

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c71e6a42b91d"
down_revision: Union[str, Sequence[str], None] = "317390a23b38"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.add_column(sa.Column("username", sa.String(length=80), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("users") as batch_op:
        batch_op.drop_column("username")
