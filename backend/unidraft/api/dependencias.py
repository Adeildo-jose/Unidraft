"""Dependências injetadas nas rotas: sessão do banco, serviços e usuário logado."""

from __future__ import annotations

from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from typing import Annotated

from fastapi import BackgroundTasks, Depends, Request
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session, sessionmaker

from unidraft.api.tokens import GerenciadorTokens
from unidraft.aplicacao import Servicos, montar_servicos
from unidraft.erros import ErroAutenticacao, ErroNaoEncontrado
from unidraft.modelos import Usuario
from unidraft.notificacoes import Notificador
from unidraft.seguranca import HasherSenha
from unidraft.servicos.seletivas import Relogio


@dataclass(frozen=True)
class Estado:
    """Objetos criados uma vez, na inicialização da API (app.state.unidraft)."""

    fabrica_sessoes: sessionmaker[Session]
    hasher: HasherSenha
    tokens: GerenciadorTokens
    notificador: Notificador
    email_habilitado: bool
    relogio: Relogio


def obter_estado(request: Request) -> Estado:
    return request.app.state.unidraft


EstadoDep = Annotated[Estado, Depends(obter_estado)]


def obter_sessao(estado: EstadoDep) -> Iterator[Session]:
    """Uma transação por requisição: confirmada no sucesso, desfeita em caso de erro."""
    with estado.fabrica_sessoes() as sessao:
        try:
            yield sessao
            sessao.commit()
        except BaseException:
            sessao.rollback()
            raise


SessaoDep = Annotated[Session, Depends(obter_sessao)]


class NotificadorEmSegundoPlano:
    """Agenda o envio de e-mails para depois que a resposta HTTP for enviada.

    Assim a requisição não fica esperando o servidor SMTP responder.
    """

    def __init__(self, tarefas: BackgroundTasks, destino: Notificador) -> None:
        self._tarefas = tarefas
        self._destino = destino

    def enviar(self, destinatarios: Iterable[str], assunto: str, corpo: str) -> bool:
        self._tarefas.add_task(self._destino.enviar, list(destinatarios), assunto, corpo)
        return True


def obter_servicos(estado: EstadoDep, sessao: SessaoDep, tarefas: BackgroundTasks) -> Servicos:
    notificador: Notificador = estado.notificador
    if estado.email_habilitado:
        notificador = NotificadorEmSegundoPlano(tarefas, estado.notificador)
    return montar_servicos(sessao, notificador, estado.hasher, estado.relogio)


ServicosDep = Annotated[Servicos, Depends(obter_servicos)]

esquema_oauth2 = OAuth2PasswordBearer(tokenUrl="/auth/login")


def obter_usuario_atual(
    token: Annotated[str, Depends(esquema_oauth2)],
    estado: EstadoDep,
    servicos: ServicosDep,
) -> Usuario:
    id_usuario = estado.tokens.ler(token)
    try:
        return servicos.contas.obter_por_id(id_usuario)
    except ErroNaoEncontrado:
        # Token válido de uma conta que já foi excluída.
        raise ErroAutenticacao("Sessão inválida. Faça login novamente.") from None


UsuarioDep = Annotated[Usuario, Depends(obter_usuario_atual)]
