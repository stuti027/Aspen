"""merge report and authentication migration heads

Revision ID: a377bc6dd2f5
Revises: 9c7d2a1b4e60, c71e6a42b91d
Create Date: 2026-12-08 19:21:36.388651

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a377bc6dd2f5'
down_revision: Union[str, Sequence[str], None] = ('9c7d2a1b4e60', 'c71e6a42b91d')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
