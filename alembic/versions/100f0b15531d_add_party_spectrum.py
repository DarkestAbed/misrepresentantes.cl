"""add party spectrum

Revision ID: 100f0b15531d
Revises: 0001
Create Date: 2026-07-18 20:31:51.016512

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = "100f0b15531d"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("parties", sa.Column("spectrum", sa.String(length=40), nullable=True))
    op.create_index(op.f("ix_parties_spectrum"), "parties", ["spectrum"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_parties_spectrum"), table_name="parties")
    op.drop_column("parties", "spectrum")
