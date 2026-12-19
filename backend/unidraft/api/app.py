"""Criação da aplicação FastAPI.

Para rodar:  uvicorn unidraft.api.app:criar_app --factory --reload
"""

from __future__ import annotations

import logging
import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import Engine

from unidraft import __version__
from unidraft.api.dependencias import Estado
from unidraft.api.erros import registrar_tratadores
from unidraft.api.rotas import auth, conta, geral, seletivas
from unidraft.api.tokens import GerenciadorTokens
from unidraft.config import Config, carregar_config
from unidraft.db.conexao import criar_engine, criar_fabrica_sessoes
from unidraft.notificacoes import Notificador, criar_notificador
from unidraft.seguranca import HasherSenha
from unidraft.servicos.seletivas import Relogio
from unidraft.tempo import agora_utc

logger = logging.getLogger(__name__)

DESCRICAO = """
API do **Unidraft**, o organizador de seletivas esportivas da UFRPE.

* **Técnicos** criam seletivas, acompanham os inscritos e podem cancelá-las.
* **Atletas** encontram seletivas do seu esporte e modalidade e se inscrevem.

Para testar as rotas protegidas aqui mesmo: cadastre-se em `POST /auth/cadastro`,
clique em **Authorize** e entre com seu e-mail (no campo *username*) e senha.
"""


def criar_app(
    config: Config | None = None,
    *,
    engine: Engine | None = None,
    hasher: HasherSenha | None = None,
    notificador: Notificador | None = None,
    relogio: Relogio = agora_utc,
) -> FastAPI:
    """Monta a API. Os parâmetros opcionais permitem trocar dependências nos testes."""
    config = config or carregar_config()
    engine_proprio = engine is None
    engine = engine or criar_engine(config.database_url)

    segredo = config.jwt_segredo
    if not segredo:
        segredo = secrets.token_urlsafe(32)
        logger.warning(
            "UNIDRAFT_JWT_SEGREDO não definido: usando um segredo temporário "
            "(os logins deixam de valer quando a API reinicia)."
        )

    @asynccontextmanager
    async def ciclo_de_vida(_app: FastAPI) -> AsyncIterator[None]:
        yield
        if engine_proprio:  # quem passou o engine (ex.: testes) cuida de fechá-lo
            engine.dispose()

    app = FastAPI(
        title="Unidraft API",
        version=__version__,
        description=DESCRICAO,
        lifespan=ciclo_de_vida,
    )
    app.state.unidraft = Estado(
        fabrica_sessoes=criar_fabrica_sessoes(engine),
        hasher=hasher or HasherSenha(),
        tokens=GerenciadorTokens(segredo, config.jwt_expiracao_minutos, relogio),
        notificador=notificador or criar_notificador(config),
        email_habilitado=notificador is not None or config.email_habilitado,
        relogio=relogio,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(config.cors_origens),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    registrar_tratadores(app)
    for modulo in (auth, conta, seletivas, geral):
        app.include_router(modulo.rotas)
    return app
