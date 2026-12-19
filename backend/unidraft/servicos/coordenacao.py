"""Coordenação de esportes: aprovação de técnicos e painel com indicadores."""

from __future__ import annotations

from dataclasses import dataclass

from unidraft import mensagens
from unidraft.erros import ErroNaoEncontrado, ErroPermissao, ErroRegraNegocio
from unidraft.modelos import (
    Funcao,
    Resultado,
    StatusConta,
    StatusInscricao,
    StatusSeletiva,
    Usuario,
)
from unidraft.notificacoes import Notificador
from unidraft.repositorios import RepositorioPainel, RepositorioUsuarios


@dataclass(frozen=True)
class EsporteNoPainel:
    esporte: str
    seletivas: int
    inscricoes: int


@dataclass(frozen=True)
class Painel:
    atletas: int
    tecnicos_ativos: int
    tecnicos_pendentes: int
    seletivas: dict[StatusSeletiva, int]
    inscricoes_confirmadas: int
    inscricoes_em_espera: int
    resultados: dict[Resultado, int]
    taxa_aprovacao: float | None  # aprovados ÷ avaliados presentes
    taxa_presenca: float | None  # presentes ÷ avaliados
    por_esporte: list[EsporteNoPainel]


class ServicoCoordenacao:
    def __init__(
        self,
        usuarios: RepositorioUsuarios,
        painel: RepositorioPainel,
        notificador: Notificador,
    ) -> None:
        self._usuarios = usuarios
        self._painel = painel
        self._notificador = notificador

    def listar_tecnicos(
        self, email_coordenacao: str, status: StatusConta | None = None
    ) -> list[Usuario]:
        self._exigir_coordenacao(email_coordenacao)
        return self._usuarios.listar(funcao=Funcao.TECNICO, status=status)

    def aprovar_tecnico(self, email_coordenacao: str, id_tecnico: int) -> Usuario:
        self._exigir_coordenacao(email_coordenacao)
        tecnico = self._tecnico(id_tecnico)
        if tecnico.status is StatusConta.ATIVA:
            raise ErroRegraNegocio("Este técnico já está aprovado.")
        tecnico.status = StatusConta.ATIVA
        self._usuarios.salvar(tecnico)
        self._notificador.enviar([tecnico.email], *mensagens.tecnico_aprovado(tecnico))
        return tecnico

    def recusar_tecnico(self, email_coordenacao: str, id_tecnico: int) -> Usuario:
        self._exigir_coordenacao(email_coordenacao)
        tecnico = self._tecnico(id_tecnico)
        if tecnico.status is not StatusConta.PENDENTE:
            raise ErroRegraNegocio("Só é possível recusar técnicos que aguardam aprovação.")
        tecnico.status = StatusConta.RECUSADA
        self._usuarios.salvar(tecnico)
        self._notificador.enviar([tecnico.email], *mensagens.tecnico_recusado(tecnico))
        return tecnico

    def painel(self, email_coordenacao: str) -> Painel:
        self._exigir_coordenacao(email_coordenacao)
        c = self._painel.contagens()

        resultados = {r: 0 for r in Resultado}
        confirmadas = espera = 0
        for (status, resultado), total in c.inscricoes.items():
            if status is StatusInscricao.CONFIRMADA:
                confirmadas += total
            else:
                espera += total
            if resultado is not None:
                resultados[resultado] += total

        avaliados = sum(resultados.values())
        presentes = avaliados - resultados[Resultado.AUSENTE]
        return Painel(
            atletas=sum(n for (f, _), n in c.usuarios.items() if f is Funcao.ATLETA),
            tecnicos_ativos=c.usuarios.get((Funcao.TECNICO, StatusConta.ATIVA), 0),
            tecnicos_pendentes=c.usuarios.get((Funcao.TECNICO, StatusConta.PENDENTE), 0),
            seletivas={s: c.seletivas.get(s, 0) for s in StatusSeletiva},
            inscricoes_confirmadas=confirmadas,
            inscricoes_em_espera=espera,
            resultados=resultados,
            taxa_aprovacao=_taxa(resultados[Resultado.APROVADO], presentes),
            taxa_presenca=_taxa(presentes, avaliados),
            por_esporte=sorted(
                (EsporteNoPainel(e, s, i) for e, (s, i) in c.por_esporte.items()),
                key=lambda item: (-item.inscricoes, item.esporte),
            ),
        )

    def _exigir_coordenacao(self, email: str) -> None:
        usuario = self._usuarios.obter(email)
        if usuario is None or not usuario.eh_coordenacao:
            raise ErroPermissao("Apenas a coordenação de esportes pode fazer isso.")

    def _tecnico(self, id_tecnico: int) -> Usuario:
        usuario = self._usuarios.obter_por_id(id_tecnico)
        if usuario is None or not usuario.eh_tecnico:
            raise ErroNaoEncontrado(f"Técnico #{id_tecnico} não encontrado.")
        return usuario


def _taxa(parte: int, total: int) -> float | None:
    return round(parte / total, 4) if total else None
