"""Entidades do domínio e sua conversão de/para dicionários (JSON)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from typing import Any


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


class StatusSeletiva(StrEnum):
    ABERTA = "aberta"
    CANCELADA = "cancelada"


@dataclass
class Usuario:
    nome: str
    email: str
    senha_hash: str
    modalidade: Modalidade
    funcao: Funcao
    esporte: str = ""

    @property
    def eh_tecnico(self) -> bool:
        return self.funcao is Funcao.TECNICO

    @property
    def eh_atleta(self) -> bool:
        return self.funcao is Funcao.ATLETA

    def to_dict(self) -> dict[str, Any]:
        return {
            "nome": self.nome,
            "email": self.email,
            "senha_hash": self.senha_hash,
            "modalidade": self.modalidade.value,
            "funcao": self.funcao.value,
            "esporte": self.esporte,
        }

    @classmethod
    def from_dict(cls, dados: dict[str, Any]) -> Usuario:
        return cls(
            nome=dados["nome"],
            email=dados["email"],
            senha_hash=dados["senha_hash"],
            modalidade=Modalidade(dados["modalidade"]),
            funcao=Funcao(dados["funcao"]),
            esporte=dados.get("esporte", ""),
        )


@dataclass
class Seletiva:
    id: int
    esporte: str
    modalidade: ModalidadeSeletiva
    data_hora: datetime
    limite: int
    email_tecnico: str
    inscritos: list[str] = field(default_factory=list)
    status: StatusSeletiva = StatusSeletiva.ABERTA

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

    def data_formatada(self) -> str:
        return self.data_hora.strftime("%d/%m/%Y às %H:%M")

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "esporte": self.esporte,
            "modalidade": self.modalidade.value,
            "data_hora": self.data_hora.isoformat(timespec="minutes"),
            "limite": self.limite,
            "email_tecnico": self.email_tecnico,
            "inscritos": list(self.inscritos),
            "status": self.status.value,
        }

    @classmethod
    def from_dict(cls, dados: dict[str, Any]) -> Seletiva:
        return cls(
            id=int(dados["id"]),
            esporte=dados["esporte"],
            modalidade=ModalidadeSeletiva(dados["modalidade"]),
            data_hora=datetime.fromisoformat(dados["data_hora"]),
            limite=int(dados["limite"]),
            email_tecnico=dados["email_tecnico"],
            inscritos=list(dados.get("inscritos", [])),
            status=StatusSeletiva(dados.get("status", StatusSeletiva.ABERTA.value)),
        )
