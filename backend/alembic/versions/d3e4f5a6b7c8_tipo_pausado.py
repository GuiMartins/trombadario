"""tipo pausado: desde quando vale de novo

`trombadice_categories.active_since`: o dia em que o pai retomou um tipo
pausado (férias, por exemplo). O prêmio daquele tipo conta dali, e não dos
dias em que ele nem valia. ADD COLUMN nulo, sem modo batch.

Revision ID: d3e4f5a6b7c8
Revises: c2d3e4f5a6b7
Create Date: 2026-12-09
"""

import sqlalchemy as sa

from alembic import op

revision = "d3e4f5a6b7c8"
down_revision = "c2d3e4f5a6b7"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("trombadice_categories", sa.Column("active_since", sa.Date(), nullable=True))


def downgrade() -> None:
    op.drop_column("trombadice_categories", "active_since")
