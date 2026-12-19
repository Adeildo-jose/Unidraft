"""Fixtures compartilhadas.

Por padrão os testes usam SQLite em memória. Para rodar no PostgreSQL:
    UNIDRAFT_TESTE_DATABASE_URL=postgresql+psycopg://usuario:senha@localhost/banco pytest
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from unidraft.db.conexao import criar_engine, criar_fabrica_sessoes
from unidraft.db.tabelas import Base
from unidraft.modelos import Funcao, Modalidade, ModalidadeSeletiva, Usuario
from unidraft.repositorios import RepositorioSeletivas, RepositorioUsuarios
from unidraft.seguranca import HasherSenha
from unidraft.servicos import ServicoContas, ServicoSeletivas

SENHA = "Senha@123"
AGORA = datetime(2027, 3, 1, 13, 0, tzinfo=UTC)  # 10h em Recife


@dataclass
class EmailEnviado:
    destinatarios: list[str]
    assunto: str
    corpo: str


@dataclass
class NotificadorFalso:
    enviados: list[EmailEnviado] = field(default_factory=list)
    funcionando: bool = True

    def enviar(self, destinatarios, assunto, corpo) -> bool:
        self.enviados.append(EmailEnviado(list(destinatarios), assunto, corpo))
        return self.funcionando


class Relogio:
    def __init__(self, agora: datetime) -> None:
        self.agora = agora

    def __call__(self) -> datetime:
        return self.agora

    def avancar(self, **kwargs) -> None:
        self.agora += timedelta(**kwargs)


# ------------------------------------------------------------------- banco


@pytest.fixture(scope="session")
def engine() -> Engine:
    engine = criar_engine(os.getenv("UNIDRAFT_TESTE_DATABASE_URL") or "sqlite://")
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture(autouse=True)
def banco_limpo(request):
    """Apaga os dados ao fim de cada teste que usou o banco."""
    yield
    if "engine" in request.fixturenames:
        engine = request.getfixturevalue("engine")
        with engine.begin() as conexao:
            for tabela in reversed(Base.metadata.sorted_tables):
                conexao.execute(tabela.delete())


@pytest.fixture
def fabrica_sessoes(engine):
    return criar_fabrica_sessoes(engine)


@pytest.fixture
def sessao(fabrica_sessoes) -> Session:
    with fabrica_sessoes() as sessao:
        yield sessao


# --------------------------------------------------------------- serviços


@pytest.fixture(scope="session")
def hasher() -> HasherSenha:
    # Custo mínimo do bcrypt: deixa os testes rápidos.
    return HasherSenha(rounds=4)


@pytest.fixture
def relogio() -> Relogio:
    return Relogio(AGORA)


@pytest.fixture
def notificador() -> NotificadorFalso:
    return NotificadorFalso()


@pytest.fixture
def repo_usuarios(sessao) -> RepositorioUsuarios:
    return RepositorioUsuarios(sessao)


@pytest.fixture
def repo_seletivas(sessao) -> RepositorioSeletivas:
    return RepositorioSeletivas(sessao)


@pytest.fixture
def seletivas(repo_seletivas, repo_usuarios, notificador, relogio) -> ServicoSeletivas:
    return ServicoSeletivas(repo_seletivas, repo_usuarios, notificador, relogio)


@pytest.fixture
def contas(repo_usuarios, seletivas, hasher) -> ServicoContas:
    return ServicoContas(repo_usuarios, seletivas, hasher)


@pytest.fixture
def criar_usuario(contas):
    def _criar(
        email: str,
        funcao: Funcao = Funcao.ATLETA,
        modalidade: Modalidade = Modalidade.MASCULINO,
        esporte: str | None = "Futsal",
        nome: str = "Fulano de Tal",
    ) -> Usuario:
        usuario = contas.cadastrar(nome, email, SENHA, modalidade, funcao)
        if esporte:
            usuario = contas.definir_esporte(email, esporte)
        return usuario

    return _criar


@pytest.fixture
def tecnico(criar_usuario) -> Usuario:
    return criar_usuario("joao.tecnico@ufrpe.br", funcao=Funcao.TECNICO, nome="João Técnico")


@pytest.fixture
def atleta(criar_usuario) -> Usuario:
    return criar_usuario("maria.atleta@ufrpe.br", nome="Maria Atleta")


@pytest.fixture
def criar_seletiva(seletivas, tecnico):
    def _criar(
        dias: int = 7,
        limite: int = 10,
        modalidade: ModalidadeSeletiva = ModalidadeSeletiva.MISTO,
        email_tecnico: str | None = None,
    ):
        return seletivas.criar(
            email_tecnico or tecnico.email, AGORA + timedelta(days=dias), limite, modalidade
        )

    return _criar
