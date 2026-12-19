"""Monta os serviços com suas dependências (repositórios, e-mail, hash de senha)."""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy.orm import Session

from unidraft.notificacoes import Notificador
from unidraft.repositorios import RepositorioSeletivas, RepositorioUsuarios
from unidraft.seguranca import HasherSenha
from unidraft.servicos import ServicoContas, ServicoSeletivas
from unidraft.servicos.seletivas import Relogio
from unidraft.tempo import agora_utc


@dataclass(frozen=True)
class Servicos:
    contas: ServicoContas
    seletivas: ServicoSeletivas


def montar_servicos(
    sessao: Session,
    notificador: Notificador,
    hasher: HasherSenha,
    relogio: Relogio = agora_utc,
) -> Servicos:
    """Cria os serviços ligados a uma sessão do banco.

    A sessão é a transação: quem chamou decide quando confirmar (commit) ou
    desfazer (rollback). Na API é uma sessão por requisição.
    """
    usuarios = RepositorioUsuarios(sessao)
    seletivas = ServicoSeletivas(RepositorioSeletivas(sessao), usuarios, notificador, relogio)
    contas = ServicoContas(usuarios, seletivas, hasher)
    return Servicos(contas=contas, seletivas=seletivas)
