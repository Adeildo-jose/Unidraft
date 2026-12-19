"""Criação da conexão com o banco e aplicação das migrações."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from unidraft.config import DIRETORIO_BACKEND


def criar_engine(url: str) -> Engine:
    url_obj = make_url(url)
    if url_obj.get_backend_name() != "sqlite":
        return create_engine(url, pool_pre_ping=True)

    opcoes: dict[str, Any] = {"connect_args": {"check_same_thread": False}}
    if url_obj.database in (None, "", ":memory:"):
        # Banco em memória: uma única conexão compartilhada (usado nos testes).
        opcoes["poolclass"] = StaticPool
    else:
        Path(url_obj.database).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, **opcoes)

    @event.listens_for(engine, "connect")
    def _ativar_chaves_estrangeiras(conexao_dbapi, _registro):
        # O SQLite só respeita ON DELETE CASCADE/SET NULL com esta opção ligada.
        cursor = conexao_dbapi.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine


def criar_fabrica_sessoes(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(engine, expire_on_commit=False)


def aplicar_migracoes(url: str) -> None:
    """Executa "alembic upgrade head" no banco indicado."""
    from alembic import command
    from alembic.config import Config as ConfigAlembic

    config = ConfigAlembic(str(DIRETORIO_BACKEND / "alembic.ini"))
    config.attributes["url"] = url
    config.attributes["configurar_log"] = False
    command.upgrade(config, "head")
