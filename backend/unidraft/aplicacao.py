"""Monta os serviços com suas dependências (repositórios, e-mail, hash, tokens)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from unidraft.notificacoes import Notificador
from unidraft.repositorios import RepositorioPainel, RepositorioSeletivas, RepositorioUsuarios
from unidraft.seguranca import HasherSenha
from unidraft.servicos import OpcoesContas, ServicoContas, ServicoCoordenacao, ServicoSeletivas
from unidraft.servicos.seletivas import Relogio
from unidraft.tempo import agora_utc
from unidraft.tokens import GerenciadorTokens


@dataclass(frozen=True)
class Servicos:
    contas: ServicoContas
    seletivas: ServicoSeletivas
    coordenacao: ServicoCoordenacao


def montar_servicos(
    sessao: Session,
    notificador: Notificador,
    hasher: HasherSenha,
    tokens: GerenciadorTokens,
    opcoes: OpcoesContas | None = None,
    relogio: Relogio = agora_utc,
) -> Servicos:
    """Cria os serviços ligados a uma sessão do banco.

    A sessão é a transação: quem chamou decide quando confirmar (commit) ou
    desfazer (rollback). Na API é uma sessão por requisição.
    """
    usuarios = RepositorioUsuarios(sessao)
    seletivas = ServicoSeletivas(RepositorioSeletivas(sessao), usuarios, notificador, relogio)
    return Servicos(
        contas=ServicoContas(usuarios, seletivas, hasher, tokens, notificador, opcoes),
        seletivas=seletivas,
        coordenacao=ServicoCoordenacao(usuarios, RepositorioPainel(sessao), notificador),
    )
