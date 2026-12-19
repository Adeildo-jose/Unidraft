"""Entidades do domínio."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum

from unidraft.tempo import para_local


class Funcao(StrEnum):
    ATLETA = "Atleta"
    TECNICO = "Técnico"


class Modalidade(StrEnum):
    """Modalidade de um usuário."""

    MASCULINO = "Masculino"
    FEMININO = "Feminino"


class ModalidadeSeletiva(StrEnum):
    """Modalidade de uma seletiva: pode aceitar todos (Misto)."""

    MASCULINO = "Masculino"
    FEMININO = "Feminino"
    MISTO = "Misto"

    def aceita(self, modalidade: Modalidade) -> bool:
        return self is ModalidadeSeletiva.MISTO or self.value == modalidade.value

    @classmethod
    def compativeis_com(cls, modalidade: Modalidade) -> tuple[ModalidadeSeletiva, ...]:
        return tuple(m for m in cls if m.aceita(modalidade))


class StatusSeletiva(StrEnum):
    ABERTA = "aberta"
    CANCELADA = "cancelada"


class Situacao(StrEnum):
    """Situação de uma seletiva do ponto de vista de quem a consulta."""

    ABERTA = "aberta"
    LOTADA = "lotada"
    ENCERRADA = "encerrada"
    CANCELADA = "cancelada"


@dataclass
class Usuario:
    nome: str
    email: str
    senha_hash: str
    modalidade: Modalidade
    funcao: Funcao
    esporte: str = ""
    id: int | None = None

    @property
    def eh_tecnico(self) -> bool:
        return self.funcao is Funcao.TECNICO

    @property
    def eh_atleta(self) -> bool:
        return self.funcao is Funcao.ATLETA


@dataclass
class Seletiva:
    esporte: str
    modalidade: ModalidadeSeletiva
    data_hora: datetime
    limite: int
    email_tecnico: str
    inscritos: list[str] = field(default_factory=list)
    status: StatusSeletiva = StatusSeletiva.ABERTA
    id: int | None = None
    # Preenchido pelo repositório, só para exibição.
    nome_tecnico: str = ""

    @property
    def vagas_restantes(self) -> int:
        return max(self.limite - len(self.inscritos), 0)

    @property
    def lotada(self) -> bool:
        return self.vagas_restantes == 0

    @property
    def cancelada(self) -> bool:
        return self.status is StatusSeletiva.CANCELADA

    def ja_ocorreu(self, agora: datetime) -> bool:
        return self.data_hora <= agora

    def esta_ativa(self, agora: datetime) -> bool:
        """Aberta e ainda no futuro: aceita inscrições e cancelamentos."""
        return not self.cancelada and not self.ja_ocorreu(agora)

    def situacao(self, agora: datetime) -> Situacao:
        if self.cancelada:
            return Situacao.CANCELADA
        if self.ja_ocorreu(agora):
            return Situacao.ENCERRADA
        if self.lotada:
            return Situacao.LOTADA
        return Situacao.ABERTA

    def data_formatada(self) -> str:
        return para_local(self.data_hora).strftime("%d/%m/%Y às %H:%M")
