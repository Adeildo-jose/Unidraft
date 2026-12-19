"""Entidades do domínio."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import StrEnum
from statistics import fmean

from unidraft.tempo import para_local

CRITERIO_PADRAO = "Desempenho geral"


class Funcao(StrEnum):
    ATLETA = "Atleta"
    TECNICO = "Técnico"
    COORDENACAO = "Coordenação"


class StatusConta(StrEnum):
    ATIVA = "ativa"
    PENDENTE = "pendente"  # técnico aguardando aprovação da coordenação
    RECUSADA = "recusada"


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
    FINALIZADA = "finalizada"  # resultado publicado


class StatusInscricao(StrEnum):
    CONFIRMADA = "confirmada"
    ESPERA = "lista_espera"


class Resultado(StrEnum):
    APROVADO = "aprovado"
    SUPLENTE = "suplente"
    REPROVADO = "reprovado"
    AUSENTE = "ausente"


class Situacao(StrEnum):
    """Situação de uma seletiva num dado momento."""

    ABERTA = "aberta"  # aceitando inscrições, com vagas
    LOTADA = "lotada"  # aceitando inscrições só na lista de espera
    INSCRICOES_ENCERRADAS = "inscricoes_encerradas"  # prazo passou, evento ainda não
    EM_AVALIACAO = "em_avaliacao"  # evento aconteceu, resultado ainda não publicado
    FINALIZADA = "finalizada"
    CANCELADA = "cancelada"


@dataclass
class Usuario:
    nome: str
    email: str
    senha_hash: str
    modalidade: Modalidade
    funcao: Funcao
    esporte: str = ""
    status: StatusConta = StatusConta.ATIVA
    email_confirmado: bool = True
    # Perfil esportivo (preenchido pelo atleta, visto pelo técnico).
    curso: str = ""
    periodo: int | None = None
    posicao: str = ""
    altura_cm: int | None = None
    experiencia: str = ""
    id: int | None = None
    criado_em: datetime | None = None

    @property
    def eh_tecnico(self) -> bool:
        return self.funcao is Funcao.TECNICO

    @property
    def eh_atleta(self) -> bool:
        return self.funcao is Funcao.ATLETA

    @property
    def eh_coordenacao(self) -> bool:
        return self.funcao is Funcao.COORDENACAO

    @property
    def ativo(self) -> bool:
        return self.status is StatusConta.ATIVA


@dataclass
class Inscricao:
    email_atleta: str
    status: StatusInscricao = StatusInscricao.CONFIRMADA
    resultado: Resultado | None = None
    notas: dict[str, float] = field(default_factory=dict)
    observacao: str = ""
    id: int | None = None
    criada_em: datetime | None = None
    nome_atleta: str = ""  # preenchido pelo repositório, só para exibição

    @property
    def confirmada(self) -> bool:
        return self.status is StatusInscricao.CONFIRMADA

    @property
    def em_espera(self) -> bool:
        return self.status is StatusInscricao.ESPERA

    @property
    def avaliada(self) -> bool:
        return self.resultado is not None

    @property
    def media(self) -> float | None:
        return round(fmean(self.notas.values()), 2) if self.notas else None


@dataclass
class Seletiva:
    titulo: str
    esporte: str
    modalidade: ModalidadeSeletiva
    local: str
    data_hora: datetime
    prazo_inscricao: datetime
    limite: int
    email_tecnico: str
    descricao: str = ""
    requisitos: str = ""
    criterios: list[str] = field(default_factory=lambda: [CRITERIO_PADRAO])
    inscricoes: list[Inscricao] = field(default_factory=list)
    status: StatusSeletiva = StatusSeletiva.ABERTA
    lembrete_enviado: bool = False
    id: int | None = None
    nome_tecnico: str = ""  # preenchido pelo repositório, só para exibição

    # ------------------------------------------------------------- inscrições

    @property
    def confirmadas(self) -> list[Inscricao]:
        return [i for i in self.inscricoes if i.confirmada]

    @property
    def lista_espera(self) -> list[Inscricao]:
        """Inscrições em espera, na ordem em que entraram."""
        return [i for i in self.inscricoes if i.em_espera]

    @property
    def vagas_restantes(self) -> int:
        return max(self.limite - len(self.confirmadas), 0)

    @property
    def lotada(self) -> bool:
        return self.vagas_restantes == 0

    def inscricao_de(self, email: str) -> Inscricao | None:
        return next((i for i in self.inscricoes if i.email_atleta == email), None)

    def posicao_na_espera(self, email: str) -> int | None:
        for posicao, inscricao in enumerate(self.lista_espera, start=1):
            if inscricao.email_atleta == email:
                return posicao
        return None

    # ----------------------------------------------------------------- estado

    @property
    def cancelada(self) -> bool:
        return self.status is StatusSeletiva.CANCELADA

    @property
    def finalizada(self) -> bool:
        return self.status is StatusSeletiva.FINALIZADA

    def ja_ocorreu(self, agora: datetime) -> bool:
        return self.data_hora <= agora

    def esta_ativa(self, agora: datetime) -> bool:
        """Aberta e ainda no futuro."""
        return self.status is StatusSeletiva.ABERTA and not self.ja_ocorreu(agora)

    def inscricoes_abertas(self, agora: datetime) -> bool:
        return self.status is StatusSeletiva.ABERTA and agora < self.prazo_inscricao

    def situacao(self, agora: datetime) -> Situacao:
        if self.cancelada:
            return Situacao.CANCELADA
        if self.finalizada:
            return Situacao.FINALIZADA
        if self.ja_ocorreu(agora):
            return Situacao.EM_AVALIACAO
        if not self.inscricoes_abertas(agora):
            return Situacao.INSCRICOES_ENCERRADAS
        return Situacao.LOTADA if self.lotada else Situacao.ABERTA

    def data_formatada(self) -> str:
        return para_local(self.data_hora).strftime("%d/%m/%Y às %H:%M")
