"""Ambiente do Alembic: conecta no banco configurado e aplica as migrações."""

from logging.config import fileConfig

from alembic import context

from unidraft.config import carregar_config
from unidraft.db.conexao import criar_engine
from unidraft.db.tabelas import Base, DataHoraUTC

config = context.config

if config.config_file_name is not None and config.attributes.get("configurar_log", True):
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def url_do_banco() -> str:
    # Quem chama pelo código (CLI, testes) passa a URL; pela linha de comando ela
    # vem do .env / variáveis de ambiente.
    return config.attributes.get("url") or carregar_config().database_url


def renderizar_item(tipo: str, objeto, _contexto) -> str | bool:
    # Migrações não devem importar código da aplicação (ele muda com o tempo):
    # o tipo DataHoraUTC é gravado como um DateTime com fuso comum.
    if tipo == "type" and isinstance(objeto, DataHoraUTC):
        return "sa.DateTime(timezone=True)"
    return False


def opcoes_comuns(url: str) -> dict:
    return {
        "target_metadata": target_metadata,
        "render_item": renderizar_item,
        # O SQLite não altera colunas no lugar: o modo "batch" recria a tabela.
        "render_as_batch": url.startswith("sqlite"),
    }


def run_migrations_offline() -> None:
    url = url_do_banco()
    context.configure(url=url, literal_binds=True, **opcoes_comuns(url))
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = url_do_banco()
    engine = criar_engine(url)
    sqlite = engine.dialect.name == "sqlite"
    with engine.connect() as conexao:
        if sqlite:
            # No modo "batch" a tabela é recriada (DROP + RENAME). Com as chaves
            # estrangeiras ligadas, o DROP apagaria em cascata as linhas que apontam
            # para ela (ex.: todas as inscrições). Elas são desligadas durante a
            # migração e a integridade é conferida no fim.
            conexao.exec_driver_sql("PRAGMA foreign_keys=OFF")
            conexao.commit()
        context.configure(connection=conexao, **opcoes_comuns(url))
        with context.begin_transaction():
            context.run_migrations()
            if sqlite:
                violacoes = conexao.exec_driver_sql("PRAGMA foreign_key_check").all()
                if violacoes:
                    raise RuntimeError(f"Migração quebrou chaves estrangeiras: {violacoes}")
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
