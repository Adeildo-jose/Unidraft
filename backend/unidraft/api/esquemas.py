"""Formatos de entrada e saída da API (validados pelo Pydantic)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from unidraft.modelos import (
    Funcao,
    Inscricao,
    Modalidade,
    ModalidadeSeletiva,
    Resultado,
    Seletiva,
    Situacao,
    StatusConta,
    StatusInscricao,
    StatusSeletiva,
    Usuario,
)
from unidraft.servicos import Painel


class Esquema(BaseModel):
    model_config = ConfigDict(extra="forbid")


def _utc(data: datetime | None) -> datetime | None:
    return data.astimezone(UTC) if data else None


# ------------------------------------------------------------------- contas


class CadastroEntrada(Esquema):
    nome: str = Field(examples=["Maria Souza"])
    email: str = Field(examples=["maria.souza@ufrpe.br"])
    senha: str = Field(examples=["Senha@123"])
    modalidade: Modalidade
    funcao: Literal[Funcao.ATLETA, Funcao.TECNICO] = Field(
        description="Contas de técnico precisam ser aprovadas pela coordenação."
    )


class UsuarioSaida(Esquema):
    id: int
    nome: str
    email: str
    funcao: Funcao
    status: StatusConta
    email_confirmado: bool
    modalidade: Modalidade
    esporte: str | None
    curso: str
    periodo: int | None
    posicao: str
    altura_cm: int | None
    experiencia: str

    @classmethod
    def de(cls, usuario: Usuario) -> UsuarioSaida:
        assert usuario.id is not None
        return cls(
            id=usuario.id,
            nome=usuario.nome,
            email=usuario.email,
            funcao=usuario.funcao,
            status=usuario.status,
            email_confirmado=usuario.email_confirmado,
            modalidade=usuario.modalidade,
            esporte=usuario.esporte or None,
            curso=usuario.curso,
            periodo=usuario.periodo,
            posicao=usuario.posicao,
            altura_cm=usuario.altura_cm,
            experiencia=usuario.experiencia,
        )


class AtualizarPerfilEntrada(Esquema):
    """Envie só os campos que quer alterar. A função não pode ser trocada."""

    nome: str | None = None
    modalidade: Modalidade | None = None
    esporte: str | None = Field(default=None, examples=["Futsal"])
    curso: str | None = Field(default=None, examples=["Licenciatura em Educação Física"])
    periodo: int | None = Field(default=None, examples=[3])
    posicao: str | None = Field(default=None, examples=["Ala"])
    altura_cm: int | None = Field(default=None, examples=[175])
    experiencia: str | None = Field(default=None, examples=["Joguei pela escola por 3 anos."])


class AlterarSenhaEntrada(Esquema):
    senha_atual: str
    nova_senha: str


class ConfirmarSenhaEntrada(Esquema):
    senha: str


class EmailEntrada(Esquema):
    email: str = Field(examples=["maria.souza@ufrpe.br"])


class TokenEntrada(Esquema):
    token: str = Field(description="Token recebido no link do e-mail.")


class RedefinirSenhaEntrada(Esquema):
    token: str = Field(description="Token recebido no link do e-mail.")
    nova_senha: str


class Token(Esquema):
    access_token: str
    token_type: str = "bearer"
    expira_em_segundos: int
    usuario: UsuarioSaida


# ---------------------------------------------------------------- seletivas


class SeletivaEntrada(Esquema):
    titulo: str = Field(examples=["Seletiva de Futsal Feminino 2027.1"])
    local: str = Field(examples=["Ginásio do DEFIS, campus Dois Irmãos"])
    data_hora: datetime = Field(
        description="Data e hora. Sem fuso horário, é considerado o horário de Recife.",
        examples=["2027-03-15T14:00:00-03:00"],
    )
    limite: int = Field(description="Número máximo de inscrições confirmadas.", examples=[20])
    modalidade: ModalidadeSeletiva
    prazo_inscricao: datetime | None = Field(
        default=None, description="Sem prazo, as inscrições vão até o horário da seletiva."
    )
    descricao: str = ""
    requisitos: str = Field(default="", examples=["Trazer tênis de quadra e atestado médico."])
    criterios: list[str] | None = Field(
        default=None,
        description='Critérios de avaliação (padrão: "Desempenho geral").',
        examples=[["Técnica", "Tática", "Condicionamento"]],
    )


class SeletivaAtualizacao(Esquema):
    """Envie só os campos que quer alterar."""

    titulo: str | None = None
    local: str | None = None
    data_hora: datetime | None = None
    prazo_inscricao: datetime | None = None
    limite: int | None = None
    modalidade: ModalidadeSeletiva | None = None
    descricao: str | None = None
    requisitos: str | None = None
    criterios: list[str] | None = None


class SeletivaSaida(Esquema):
    id: int
    titulo: str
    descricao: str
    esporte: str
    modalidade: ModalidadeSeletiva
    local: str
    requisitos: str
    data_hora: datetime
    prazo_inscricao: datetime
    limite: int
    confirmados: int
    em_espera: int
    vagas_restantes: int
    criterios: list[str]
    status: StatusSeletiva
    situacao: Situacao
    tecnico: str = Field(description="Nome do técnico responsável.")

    @classmethod
    def de(cls, seletiva: Seletiva, agora: datetime) -> SeletivaSaida:
        assert seletiva.id is not None
        return cls(
            id=seletiva.id,
            titulo=seletiva.titulo,
            descricao=seletiva.descricao,
            esporte=seletiva.esporte,
            modalidade=seletiva.modalidade,
            local=seletiva.local,
            requisitos=seletiva.requisitos,
            data_hora=seletiva.data_hora.astimezone(UTC),
            prazo_inscricao=seletiva.prazo_inscricao.astimezone(UTC),
            limite=seletiva.limite,
            confirmados=len(seletiva.confirmadas),
            em_espera=len(seletiva.lista_espera),
            vagas_restantes=seletiva.vagas_restantes,
            criterios=list(seletiva.criterios),
            status=seletiva.status,
            situacao=seletiva.situacao(agora),
            tecnico=seletiva.nome_tecnico,
        )


class MinhaInscricaoSaida(Esquema):
    """Inscrição do atleta logado. Resultado e notas só aparecem depois de publicados."""

    id: int
    status: StatusInscricao
    posicao_espera: int | None
    resultado: Resultado | None = None
    notas: dict[str, float] | None = None
    media: float | None = None
    observacao: str | None = None

    @classmethod
    def de(cls, seletiva: Seletiva, inscricao: Inscricao) -> MinhaInscricaoSaida:
        assert inscricao.id is not None
        saida = cls(
            id=inscricao.id,
            status=inscricao.status,
            posicao_espera=seletiva.posicao_na_espera(inscricao.email_atleta),
        )
        if seletiva.finalizada and inscricao.confirmada:
            saida.resultado = inscricao.resultado
            saida.notas = dict(inscricao.notas)
            saida.media = inscricao.media
            saida.observacao = inscricao.observacao
        return saida


class SeletivaAtletaSaida(SeletivaSaida):
    minha_inscricao: MinhaInscricaoSaida | None = Field(
        description="Inscrição do atleta logado nesta seletiva, se houver."
    )

    @classmethod
    def para_atleta(cls, seletiva: Seletiva, agora: datetime, email: str) -> SeletivaAtletaSaida:
        inscricao = seletiva.inscricao_de(email)
        return cls(
            **SeletivaSaida.de(seletiva, agora).model_dump(),
            minha_inscricao=MinhaInscricaoSaida.de(seletiva, inscricao) if inscricao else None,
        )


class PerfilAtletaSaida(Esquema):
    id: int
    nome: str
    email: str
    modalidade: Modalidade
    curso: str
    periodo: int | None
    posicao: str
    altura_cm: int | None
    experiencia: str

    @classmethod
    def de(cls, usuario: Usuario) -> PerfilAtletaSaida:
        assert usuario.id is not None
        return cls(
            id=usuario.id,
            nome=usuario.nome,
            email=usuario.email,
            modalidade=usuario.modalidade,
            curso=usuario.curso,
            periodo=usuario.periodo,
            posicao=usuario.posicao,
            altura_cm=usuario.altura_cm,
            experiencia=usuario.experiencia,
        )


class InscricaoTecnicoSaida(Esquema):
    """Inscrição vista pelo técnico dono da seletiva."""

    id: int
    status: StatusInscricao
    posicao_espera: int | None
    inscrita_em: datetime | None
    resultado: Resultado | None
    notas: dict[str, float]
    media: float | None
    observacao: str
    atleta: PerfilAtletaSaida

    @classmethod
    def de(cls, seletiva: Seletiva, inscricao: Inscricao, atleta: Usuario) -> InscricaoTecnicoSaida:
        assert inscricao.id is not None
        return cls(
            id=inscricao.id,
            status=inscricao.status,
            posicao_espera=seletiva.posicao_na_espera(inscricao.email_atleta),
            inscrita_em=_utc(inscricao.criada_em),
            resultado=inscricao.resultado,
            notas=dict(inscricao.notas),
            media=inscricao.media,
            observacao=inscricao.observacao,
            atleta=PerfilAtletaSaida.de(atleta),
        )


class AvaliacaoEntrada(Esquema):
    resultado: Resultado
    notas: dict[str, float] = Field(
        default_factory=dict,
        description="Uma nota de 0 a 10 por critério da seletiva (vazio se ausente).",
        examples=[{"Técnica": 8.5, "Tática": 7, "Condicionamento": 9}],
    )
    observacao: str = Field(default="", examples=["Ótima leitura de jogo."])


class AvaliacaoSaida(Esquema):
    id_inscricao: int
    nome: str
    resultado: Resultado | None
    notas: dict[str, float]
    media: float | None
    observacao: str

    @classmethod
    def de(cls, inscricao: Inscricao) -> AvaliacaoSaida:
        assert inscricao.id is not None
        return cls(
            id_inscricao=inscricao.id,
            nome=inscricao.nome_atleta,
            resultado=inscricao.resultado,
            notas=dict(inscricao.notas),
            media=inscricao.media,
            observacao=inscricao.observacao,
        )


class PosicaoRanking(AvaliacaoSaida):
    posicao: int


# --------------------------------------------------------------- coordenação


class EsporteNoPainelSaida(Esquema):
    esporte: str
    seletivas: int
    inscricoes: int


class PainelSaida(Esquema):
    atletas: int
    tecnicos_ativos: int
    tecnicos_pendentes: int
    seletivas: dict[StatusSeletiva, int]
    inscricoes_confirmadas: int
    inscricoes_em_espera: int
    resultados: dict[Resultado, int]
    taxa_aprovacao: float | None = Field(description="Aprovados ÷ avaliados presentes.")
    taxa_presenca: float | None = Field(description="Presentes ÷ avaliados.")
    por_esporte: list[EsporteNoPainelSaida]

    @classmethod
    def de(cls, painel: Painel) -> PainelSaida:
        return cls(
            atletas=painel.atletas,
            tecnicos_ativos=painel.tecnicos_ativos,
            tecnicos_pendentes=painel.tecnicos_pendentes,
            seletivas=painel.seletivas,
            inscricoes_confirmadas=painel.inscricoes_confirmadas,
            inscricoes_em_espera=painel.inscricoes_em_espera,
            resultados=painel.resultados,
            taxa_aprovacao=painel.taxa_aprovacao,
            taxa_presenca=painel.taxa_presenca,
            por_esporte=[
                EsporteNoPainelSaida(
                    esporte=e.esporte, seletivas=e.seletivas, inscricoes=e.inscricoes
                )
                for e in painel.por_esporte
            ],
        )


# -------------------------------------------------------------------- geral


class EsportesSaida(Esquema):
    individuais: list[str]
    coletivos: list[str]


class Erro(Esquema):
    detail: str
