"""Monta os serviços com suas dependências (repositórios, e-mail, hash de senha)."""

from __future__ import annotations

from dataclasses import dataclass

from unidraft.config import Config
from unidraft.notificacoes import criar_notificador
from unidraft.repositorios import RepositorioSeletivas, RepositorioUsuarios
from unidraft.seguranca import HasherSenha
from unidraft.servicos import ServicoContas, ServicoSeletivas


@dataclass(frozen=True)
class Aplicacao:
    contas: ServicoContas
    seletivas: ServicoSeletivas
    email_habilitado: bool


def criar_aplicacao(config: Config) -> Aplicacao:
    usuarios = RepositorioUsuarios(config.diretorio_dados / "usuarios.json")
    seletivas = ServicoSeletivas(
        seletivas=RepositorioSeletivas(config.diretorio_dados / "seletivas.json"),
        usuarios=usuarios,
        notificador=criar_notificador(config),
    )
    contas = ServicoContas(usuarios=usuarios, seletivas=seletivas, hasher=HasherSenha())
    return Aplicacao(contas=contas, seletivas=seletivas, email_habilitado=config.email_habilitado)
