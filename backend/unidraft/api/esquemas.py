"""Formatos de entrada e saída da API (validados pelo Pydantic)."""

from __future__ import annotations

from datetime import UTC, datetime

from pydantic import BaseModel, ConfigDict, Field

from unidraft.modelos import (
    Funcao,
    Modalidade,
    ModalidadeSeletiva,
    Seletiva,
    Situacao,
    Usuario,
)


class Esquema(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ----------------------------------------------------------------- usuários


class CadastroEntrada(Esquema):
    nome: str = Field(examples=["Maria Souza"])
    email: str = Field(examples=["maria.souza@ufrpe.br"])
    senha: str = Field(examples=["Senha@123"])
    modalidade: Modalidade
    funcao: Funcao


class UsuarioSaida(Esquema):
    id: int
    nome: str
    email: str
    funcao: Funcao
    modalidade: Modalidade
    esporte: str | None

    @classmethod
    def de(cls, usuario: Usuario) -> UsuarioSaida:
        assert usuario.id is not None
        return cls(
            id=usuario.id,
            nome=usuario.nome,
            email=usuario.email,
            funcao=usuario.funcao,
            modalidade=usuario.modalidade,
            esporte=usuario.esporte or None,
        )


class AtualizarPerfilEntrada(Esquema):
    """Envie só os campos que quer alterar."""

    nome: str | None = None
    modalidade: Modalidade | None = None
    esporte: str | None = Field(default=None, examples=["Futsal"])


class AlterarSenhaEntrada(Esquema):
    senha_atual: str
    nova_senha: str


class ConfirmarSenhaEntrada(Esquema):
    senha: str


class Token(Esquema):
    access_token: str
    token_type: str = "bearer"
    expira_em_segundos: int
    usuario: UsuarioSaida


# ---------------------------------------------------------------- seletivas


class SeletivaEntrada(Esquema):
    data_hora: datetime = Field(
        description="Data e hora. Sem fuso horário, é considerado o horário de Recife.",
        examples=["2027-03-15T14:00:00-03:00"],
    )
    limite: int = Field(description="Número máximo de inscritos.", examples=[20])
    modalidade: ModalidadeSeletiva


class SeletivaSaida(Esquema):
    id: int
    esporte: str
    modalidade: ModalidadeSeletiva
    data_hora: datetime
    limite: int
    inscritos: int
    vagas_restantes: int
    situacao: Situacao
    tecnico: str = Field(description="Nome do técnico responsável.")

    @classmethod
    def de(cls, seletiva: Seletiva, agora: datetime) -> SeletivaSaida:
        assert seletiva.id is not None
        return cls(
            id=seletiva.id,
            esporte=seletiva.esporte,
            modalidade=seletiva.modalidade,
            data_hora=seletiva.data_hora.astimezone(UTC),
            limite=seletiva.limite,
            inscritos=len(seletiva.inscritos),
            vagas_restantes=seletiva.vagas_restantes,
            situacao=seletiva.situacao(agora),
            tecnico=seletiva.nome_tecnico,
        )


class SeletivaAtletaSaida(SeletivaSaida):
    inscrito: bool = Field(description="Se o atleta logado está inscrito.")

    @classmethod
    def para_atleta(cls, seletiva: Seletiva, agora: datetime, email: str) -> SeletivaAtletaSaida:
        base = SeletivaSaida.de(seletiva, agora).model_dump()
        return cls(**base, inscrito=email in seletiva.inscritos)


class InscritoSaida(Esquema):
    nome: str
    email: str
    modalidade: Modalidade


class EsportesSaida(Esquema):
    individuais: list[str]
    coletivos: list[str]


class Erro(Esquema):
    detail: str
