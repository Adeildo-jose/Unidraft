"""Fase 2: avaliação, lista de espera, coordenação e perfil do atleta

Revision ID: 159192c579ef
Revises: 5191886bfe7f
Create Date: 2026-12-19

Seletivas que já existiam recebem: título "Seletiva de <esporte>", local "A definir",
prazo de inscrição igual à data da seletiva e o critério "Desempenho geral".
Usuários que já existiam continuam ativos e com e-mail confirmado.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "159192c579ef"
down_revision: str | Sequence[str] | None = "5191886bfe7f"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def texto_enum(*valores: str, nome: str) -> sa.Enum:
    return sa.Enum(*valores, name=nome, native_enum=False, length=20)


def upgrade() -> None:
    """Adiciona as colunas novas e preenche os dados que já existiam."""
    with op.batch_alter_table("usuarios") as tabela:
        tabela.add_column(
            sa.Column(
                "status",
                texto_enum("ativa", "pendente", "recusada", nome="statusconta"),
                server_default="ativa",
                nullable=False,
            )
        )
        tabela.add_column(
            sa.Column("email_confirmado", sa.Boolean(), server_default=sa.true(), nullable=False)
        )
        tabela.add_column(sa.Column("curso", sa.String(100), server_default="", nullable=False))
        tabela.add_column(sa.Column("periodo", sa.Integer(), nullable=True))
        tabela.add_column(sa.Column("posicao", sa.String(60), server_default="", nullable=False))
        tabela.add_column(sa.Column("altura_cm", sa.Integer(), nullable=True))
        tabela.add_column(sa.Column("experiencia", sa.Text(), server_default="", nullable=False))

    # 1) Colunas obrigatórias entram como opcionais, 2) os dados antigos são
    # preenchidos e 3) só então elas passam a ser obrigatórias.
    with op.batch_alter_table("seletivas") as tabela:
        tabela.add_column(sa.Column("titulo", sa.String(120), nullable=True))
        tabela.add_column(sa.Column("descricao", sa.Text(), server_default="", nullable=False))
        tabela.add_column(sa.Column("local", sa.String(200), nullable=True))
        tabela.add_column(sa.Column("requisitos", sa.Text(), server_default="", nullable=False))
        tabela.add_column(sa.Column("prazo_inscricao", sa.DateTime(timezone=True), nullable=True))
        tabela.add_column(sa.Column("criterios", sa.JSON(), nullable=True))
        tabela.add_column(
            sa.Column("lembrete_enviado", sa.Boolean(), server_default=sa.false(), nullable=False)
        )

    seletivas = sa.table(
        "seletivas",
        sa.column("esporte", sa.String),
        sa.column("titulo", sa.String),
        sa.column("local", sa.String),
        sa.column("data_hora", sa.DateTime(timezone=True)),
        sa.column("prazo_inscricao", sa.DateTime(timezone=True)),
        sa.column("criterios", sa.JSON),
    )
    op.execute(
        seletivas.update().values(
            titulo=sa.literal("Seletiva de ") + seletivas.c.esporte,
            local="A definir",
            prazo_inscricao=seletivas.c.data_hora,
            criterios=["Desempenho geral"],
        )
    )

    with op.batch_alter_table("seletivas") as tabela:
        tabela.alter_column("titulo", existing_type=sa.String(120), nullable=False)
        tabela.alter_column("local", existing_type=sa.String(200), nullable=False)
        tabela.alter_column(
            "prazo_inscricao", existing_type=sa.DateTime(timezone=True), nullable=False
        )
        tabela.alter_column("criterios", existing_type=sa.JSON(), nullable=False)
        tabela.create_check_constraint("prazo_antes_da_data", "prazo_inscricao <= data_hora")
        tabela.create_index("ix_seletivas_status", ["status"])

    with op.batch_alter_table("inscricoes") as tabela:
        tabela.add_column(
            sa.Column(
                "status",
                texto_enum("confirmada", "lista_espera", nome="statusinscricao"),
                server_default="confirmada",
                nullable=False,
            )
        )
        tabela.add_column(
            sa.Column(
                "resultado",
                texto_enum("aprovado", "suplente", "reprovado", "ausente", nome="resultado"),
                nullable=True,
            )
        )
        tabela.add_column(sa.Column("notas", sa.JSON(), nullable=True))
        tabela.add_column(sa.Column("observacao", sa.Text(), server_default="", nullable=False))

    inscricoes = sa.table("inscricoes", sa.column("notas", sa.JSON))
    op.execute(inscricoes.update().values(notas={}))
    with op.batch_alter_table("inscricoes") as tabela:
        tabela.alter_column("notas", existing_type=sa.JSON(), nullable=False)


def downgrade() -> None:
    """Remove as colunas da Fase 2 (os dados delas são perdidos)."""
    with op.batch_alter_table("inscricoes") as tabela:
        for coluna in ("observacao", "notas", "resultado", "status"):
            tabela.drop_column(coluna)

    with op.batch_alter_table("seletivas") as tabela:
        tabela.drop_index("ix_seletivas_status")
        tabela.drop_constraint(op.f("ck_seletivas_prazo_antes_da_data"), type_="check")
        for coluna in (
            "lembrete_enviado",
            "criterios",
            "prazo_inscricao",
            "requisitos",
            "local",
            "descricao",
            "titulo",
        ):
            tabela.drop_column(coluna)

    with op.batch_alter_table("usuarios") as tabela:
        for coluna in (
            "experiencia",
            "altura_cm",
            "posicao",
            "periodo",
            "curso",
            "email_confirmado",
            "status",
        ):
            tabela.drop_column(coluna)
