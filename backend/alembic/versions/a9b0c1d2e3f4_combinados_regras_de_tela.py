"""combinados: castigo em minutos de tela e prêmio no tipo, regras de tela do filho

Revision ID: a9b0c1d2e3f4
Revises: f2a3b4c5d6e7
Create Date: 2026-12-09

Os Combinados (a folha impressa da casa) passam a morar aqui. Cada tipo ganha a
escada de minutos de tela que a besteira custa e o prêmio por semanas sem ela;
cada filho ganha a regra de tela do dia; e a casa ganha os prêmios gerais
("1 semana sem nenhuma besteira").

**Só aditiva, e nada decide pela casa.** Toda instalação chega com zero nos
minutos e sem prêmio: nenhum tipo passa a descontar tela até o pai preencher -
mesmo princípio dos dias de castigo em `f2a3b4c5d6e7`. `steps` e `reset_days`
chegam com o formato dos Combinados (3 degraus, zera em 7 dias), que não custam
nada enquanto `first_minutes` for zero.

As colunas novas em `trombadice_categories` são `add_column` direto, sem modo
batch: nenhuma constraint nova, então nada de recriar a tabela (ver a armadilha
descrita em `f2a3b4c5d6e7`). As duas tabelas novas não têm quem as referencie,
então a FK de `screen_rules` para `users` nasce no `create_table`, sem risco.
"""

import sqlalchemy as sa

from alembic import op

revision = "a9b0c1d2e3f4"
down_revision = "f2a3b4c5d6e7"
branch_labels = None
depends_on = None

INTEIROS = {
    "first_minutes": "0",
    "step_minutes": "0",
    "steps": "3",
    "cap_minutes": "0",
    "reset_days": "7",
    "reward_weeks": "0",
    "reward_minutes": "0",
}


def upgrade() -> None:
    for coluna, padrao in INTEIROS.items():
        op.add_column(
            "trombadice_categories",
            sa.Column(coluna, sa.Integer(), nullable=False, server_default=padrao),
        )
    op.add_column(
        "trombadice_categories",
        sa.Column("reward_text", sa.String(120), nullable=False, server_default=""),
    )

    op.create_table(
        "screen_rules",
        sa.Column(
            "child_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            primary_key=True,
        ),
        sa.Column("phone_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("game_minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("deduct_order", sa.String(10), nullable=False, server_default="game"),
        sa.Column("carry_over", sa.Boolean(), nullable=False, server_default=sa.text("1")),
        sa.Column("carry_max_days", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("weekend_bonus_cap", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("since", sa.Date(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "general_rewards",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("weeks", sa.Integer(), nullable=False),
        sa.Column("minutes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("text", sa.String(120), nullable=False, server_default=""),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("general_rewards")
    op.drop_table("screen_rules")
    # `drop_column` direto, nunca modo batch: recriar `trombadice_categories`
    # bate na FK RESTRICT das anotações que apontam para ela.
    for coluna in ["reward_text", *reversed(INTEIROS)]:
        op.drop_column("trombadice_categories", coluna)
