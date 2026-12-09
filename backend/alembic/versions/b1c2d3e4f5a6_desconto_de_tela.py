"""desconto de tela no lugar do castigo em dias

A besteira registrada passa a custar minutos de tela (`screen_penalties`), não
mais dias de castigo. Tabela nova, sem modo batch e sem tocar o que existe: os
castigos em dias continuam no banco como foram dados.

Revision ID: b1c2d3e4f5a6
Revises: a9b0c1d2e3f4
Create Date: 2026-12-09
"""

import sqlalchemy as sa

from alembic import op

revision = "b1c2d3e4f5a6"
down_revision = "a9b0c1d2e3f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "screen_penalties",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "child_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "trombadice_id",
            sa.Integer(),
            sa.ForeignKey("trombadices.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("minutes", sa.Integer(), nullable=False),
        sa.Column("occurrence", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("day", sa.Date(), nullable=False),
        sa.Column("forgiven_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("seen_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "author_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_screen_penalties_child_id", "screen_penalties", ["child_id"])
    op.create_index("ix_screen_penalties_trombadice_id", "screen_penalties", ["trombadice_id"])
    op.create_index("ix_screen_penalties_day", "screen_penalties", ["day"])


def downgrade() -> None:
    op.drop_table("screen_penalties")
