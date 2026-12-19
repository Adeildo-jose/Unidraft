"""Tabelas do banco de dados (modelos ORM do SQLAlchemy).

São separadas das entidades do domínio (unidraft.modelos): os repositórios
convertem de um para o outro, e as regras de negócio não dependem do banco.
"""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    Dialect,
    Enum,
    ForeignKey,
    MetaData,
    String,
    TypeDecorator,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from unidraft.modelos import Funcao, Modalidade, ModalidadeSeletiva, StatusSeletiva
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
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)


class SeletivaTabela(Base):
    __tablename__ = "seletivas"
    __table_args__ = (CheckConstraint("limite > 0", name="limite_positivo"), SEM_REUSO_DE_ID)

    id: Mapped[int] = mapped_column(primary_key=True)
    esporte: Mapped[str] = mapped_column(String(60), index=True)
    modalidade: Mapped[ModalidadeSeletiva] = mapped_column(coluna_enum(ModalidadeSeletiva))
    data_hora: Mapped[datetime] = mapped_column(DataHoraUTC, index=True)
    limite: Mapped[int]
    status: Mapped[StatusSeletiva] = mapped_column(
        coluna_enum(StatusSeletiva), default=StatusSeletiva.ABERTA
    )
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
    criada_em: Mapped[datetime] = mapped_column(DataHoraUTC, default=agora_utc)

    seletiva: Mapped[SeletivaTabela] = relationship(back_populates="inscricoes")
    atleta: Mapped[UsuarioTabela] = relationship(lazy="joined")
