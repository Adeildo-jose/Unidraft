"""Tabelas do banco de dados (modelos ORM do SQLAlchemy).

São separadas das entidades do domínio (unidraft.modelos): os repositórios
convertem de um para o outro, e as regras de negócio não dependem do banco.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    Dialect,
    Enum,
    ForeignKey,
    MetaData,
    String,
    Text,
    TypeDecorator,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from unidraft.modelos import (
    Funcao,
    Modalidade,
    ModalidadeSeletiva,
    Resultado,
    StatusConta,
    StatusInscricao,
    StatusSeletiva,
)
from unidraft.tempo import agora_utc

# Nomes previsíveis para índices e restrições: deixa as migrações estáveis.
CONVENCAO_NOMES = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=CONVENCAO_NOMES)


# No SQLite, sem AUTOINCREMENT o id de uma linha apagada pode ser reaproveitado:
# o token de uma conta excluída passaria a valer para a próxima conta criada.
SEM_REUSO_DE_ID = {"sqlite_autoincrement": True}


class DataHoraUTC(TypeDecorator[datetime]):
    """Grava sempre em UTC e devolve datetime com fuso, inclusive no SQLite."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("Datas precisam ter fuso horário.")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:  # o SQLite não guarda o fuso
            value = value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


def coluna_enum(enum: type[StrEnum]) -> Enum:
    """Guarda o valor do enum ("Técnico"), e não o nome ("TECNICO"), como texto."""
    return Enum(
        enum,
        native_enum=False,
        length=20,
        values_callable=lambda membros: [m.value for m in membros],
        validate_strings=True,
    )


class UsuarioTabela(Base):
    __tablename__ = "usuarios"
    __table_args__ = SEM_REUSO_DE_ID

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(100))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    senha_hash: Mapped[str] = mapped_column(String(100))
    funcao: Mapped[Funcao] = mapped_column(coluna_enum(Funcao))
    modalidade: Mapped[Modalidade] = mapped_column(coluna_enum(Modalidade))
    esporte: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[StatusConta] = mapped_column(
        coluna_enum(StatusConta), default=StatusConta.ATIVA, server_default=StatusConta.ATIVA.value
    )
    email_confirmado: Mapped[bool] = mapped_column(Boolean, default=True, server_default=true())
    curso: Mapped[str] = mapped_column(String(100), default="", server_default="")
    periodo: Mapped[int | None]
    posicao: Mapped[str] = mapped_column(String(60), default="", server_default="")
    altura_cm: Mapped[int | None]
    experiencia: Mapped[str] = mapped_column(Text, default="", server_default="")
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)


class SeletivaTabela(Base):
    __tablename__ = "seletivas"
    __table_args__ = (
        CheckConstraint("limite > 0", name="limite_positivo"),
        CheckConstraint("prazo_inscricao <= data_hora", name="prazo_antes_da_data"),
        SEM_REUSO_DE_ID,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    titulo: Mapped[str] = mapped_column(String(120))
    descricao: Mapped[str] = mapped_column(Text, default="", server_default="")
    esporte: Mapped[str] = mapped_column(String(60), index=True)
    modalidade: Mapped[ModalidadeSeletiva] = mapped_column(coluna_enum(ModalidadeSeletiva))
    local: Mapped[str] = mapped_column(String(200))
    requisitos: Mapped[str] = mapped_column(Text, default="", server_default="")
    data_hora: Mapped[datetime] = mapped_column(DataHoraUTC, index=True)
    prazo_inscricao: Mapped[datetime] = mapped_column(DataHoraUTC)
    limite: Mapped[int]
    criterios: Mapped[list[str]] = mapped_column(JSON)
    status: Mapped[StatusSeletiva] = mapped_column(
        coluna_enum(StatusSeletiva), default=StatusSeletiva.ABERTA, index=True
    )
    lembrete_enviado: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # Se o técnico excluir a conta, as seletivas passadas continuam no histórico.
    tecnico_id: Mapped[int | None] = mapped_column(
        ForeignKey("usuarios.id", ondelete="SET NULL"), index=True
    )
    criada_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)

    tecnico: Mapped[UsuarioTabela | None] = relationship(lazy="joined")
    inscricoes: Mapped[list[InscricaoTabela]] = relationship(
        back_populates="seletiva",
        cascade="all, delete-orphan",
        order_by="InscricaoTabela.id",
        lazy="selectin",
    )


class InscricaoTabela(Base):
    __tablename__ = "inscricoes"
    # Garante no próprio banco que ninguém se inscreve duas vezes na mesma seletiva.
    __table_args__ = (UniqueConstraint("seletiva_id", "atleta_id"), SEM_REUSO_DE_ID)

    id: Mapped[int] = mapped_column(primary_key=True)
    seletiva_id: Mapped[int] = mapped_column(
        ForeignKey("seletivas.id", ondelete="CASCADE"), index=True
    )
    atleta_id: Mapped[int] = mapped_column(
        ForeignKey("usuarios.id", ondelete="CASCADE"), index=True
    )
    status: Mapped[StatusInscricao] = mapped_column(
        coluna_enum(StatusInscricao),
        default=StatusInscricao.CONFIRMADA,
        server_default=StatusInscricao.CONFIRMADA.value,
    )
    resultado: Mapped[Resultado | None] = mapped_column(coluna_enum(Resultado))
    notas: Mapped[dict[str, float]] = mapped_column(JSON, default=dict)
    observacao: Mapped[str] = mapped_column(Text, default="", server_default="")
    criada_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)

    seletiva: Mapped[SeletivaTabela] = relationship(back_populates="inscricoes")
    atleta: Mapped[UsuarioTabela] = relationship(lazy="joined")
