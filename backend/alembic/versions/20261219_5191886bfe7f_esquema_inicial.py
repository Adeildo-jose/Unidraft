"""esquema inicial

Revision ID: 5191886bfe7f
Revises:
Create Date: 2026-12-19 08:04:18.271361

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5191886bfe7f"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Cria as tabelas de usuários, seletivas e inscrições."""
    op.create_table(
        "usuarios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("nome", sa.String(length=100), nullable=False),
        sa.Column("email", sa.String(length=254), nullable=False),
        sa.Column("senha_hash", sa.String(length=100), nullable=False),
        sa.Column(
            "funcao",
            sa.Enum("Atleta", "Técnico", name="funcao", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column(
            "modalidade",
            sa.Enum("Masculino", "Feminino", name="modalidade", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("esporte", sa.String(length=60), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_usuarios")),
        sqlite_autoincrement=True,
    )
    op.create_index(op.f("ix_usuarios_email"), "usuarios", ["email"], unique=True)
    op.create_table(
        "seletivas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("esporte", sa.String(length=60), nullable=False),
        sa.Column(
            "modalidade",
            sa.Enum(
                "Masculino",
                "Feminino",
                "Misto",
                name="modalidadeseletiva",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("data_hora", sa.DateTime(timezone=True), nullable=False),
        sa.Column("limite", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            sa.Enum("aberta", "cancelada", name="statusseletiva", native_enum=False, length=20),
            nullable=False,
        ),
        sa.Column("tecnico_id", sa.Integer(), nullable=True),
        sa.Column("criada_em", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("limite > 0", name=op.f("ck_seletivas_limite_positivo")),
        sa.ForeignKeyConstraint(
            ["tecnico_id"],
            ["usuarios.id"],
            name=op.f("fk_seletivas_tecnico_id_usuarios"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_seletivas")),
        sqlite_autoincrement=True,
    )
    op.create_index(op.f("ix_seletivas_data_hora"), "seletivas", ["data_hora"], unique=False)
    op.create_index(op.f("ix_seletivas_esporte"), "seletivas", ["esporte"], unique=False)
    op.create_index(op.f("ix_seletivas_tecnico_id"), "seletivas", ["tecnico_id"], unique=False)
    op.create_table(
        "inscricoes",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("seletiva_id", sa.Integer(), nullable=False),
        sa.Column("atleta_id", sa.Integer(), nullable=False),
        sa.Column("criada_em", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["atleta_id"],
            ["usuarios.id"],
            name=op.f("fk_inscricoes_atleta_id_usuarios"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["seletiva_id"],
            ["seletivas.id"],
            name=op.f("fk_inscricoes_seletiva_id_seletivas"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_inscricoes")),
        sa.UniqueConstraint("seletiva_id", "atleta_id", name=op.f("uq_inscricoes_seletiva_id")),
        sqlite_autoincrement=True,
    )
    op.create_index(op.f("ix_inscricoes_atleta_id"), "inscricoes", ["atleta_id"], unique=False)
    op.create_index(op.f("ix_inscricoes_seletiva_id"), "inscricoes", ["seletiva_id"], unique=False)


def downgrade() -> None:
    """Remove as tabelas."""
    op.drop_index(op.f("ix_inscricoes_seletiva_id"), table_name="inscricoes")
    op.drop_index(op.f("ix_inscricoes_atleta_id"), table_name="inscricoes")
    op.drop_table("inscricoes")
    op.drop_index(op.f("ix_seletivas_tecnico_id"), table_name="seletivas")
    op.drop_index(op.f("ix_seletivas_esporte"), table_name="seletivas")
    op.drop_index(op.f("ix_seletivas_data_hora"), table_name="seletivas")
    op.drop_table("seletivas")
    op.drop_index(op.f("ix_usuarios_email"), table_name="usuarios")
    op.drop_table("usuarios")
