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
from unidraft.modelos import Funcao, Modalidade, ModalidadeSeletiva, StatusConta, Usuario
from unidraft.repositorios import RepositorioPainel, RepositorioSeletivas, RepositorioUsuarios
from unidraft.seguranca import HasherSenha
from unidraft.servicos import (
    DadosSeletiva,
    OpcoesContas,
    ServicoContas,
    ServicoCoordenacao,
    ServicoSeletivas,
)
from unidraft.tokens import GerenciadorTokens

SENHA = "Senha@123"
SEGREDO = "segredo-de-teste-com-tamanho-suficiente"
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

    def para(self, email: str) -> list[EmailEnviado]:
        return [e for e in self.enviados if email in e.destinatarios]

    def ultimo_link(self, email: str) -> str:
        """Token do último link (confirmação/redefinição) enviado para o e-mail."""
        corpo = self.para(email)[-1].corpo
        return corpo.split("token=", 1)[1].split()[0]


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
def tokens(relogio) -> GerenciadorTokens:
    return GerenciadorTokens(SEGREDO, relogio)


@pytest.fixture
def opcoes() -> OpcoesContas:
    return OpcoesContas(url_frontend="https://unidraft.app")


@pytest.fixture
def contas(repo_usuarios, seletivas, hasher, tokens, notificador, opcoes) -> ServicoContas:
    return ServicoContas(repo_usuarios, seletivas, hasher, tokens, notificador, opcoes)


@pytest.fixture
def coordenacao(repo_usuarios, sessao, notificador) -> ServicoCoordenacao:
    return ServicoCoordenacao(repo_usuarios, RepositorioPainel(sessao), notificador)


@pytest.fixture
def coordenador(contas) -> Usuario:
    return contas.criar_coordenacao("Carla Coordenadora", "carla.coord@ufrpe.br", SENHA)


@pytest.fixture
def criar_usuario(contas, repo_usuarios):
    def _criar(
        email: str,
        funcao: Funcao = Funcao.ATLETA,
        modalidade: Modalidade = Modalidade.MASCULINO,
        esporte: str | None = "Futsal",
        nome: str = "Fulano de Tal",
        aprovado: bool = True,
    ) -> Usuario:
        usuario = contas.cadastrar(nome, email, SENHA, modalidade, funcao)
        if esporte:
            usuario = contas.definir_esporte(email, esporte)
        if funcao is Funcao.TECNICO and aprovado:
            usuario.status = StatusConta.ATIVA
            usuario = repo_usuarios.salvar(usuario)
        return usuario

    return _criar


@pytest.fixture
def tecnico(criar_usuario) -> Usuario:
    return criar_usuario("joao.tecnico@ufrpe.br", funcao=Funcao.TECNICO, nome="João Técnico")


@pytest.fixture
def atleta(criar_usuario) -> Usuario:
    return criar_usuario("maria.atleta@ufrpe.br", nome="Maria Atleta")


def dados_seletiva(**campos) -> DadosSeletiva:
    padrao = {
        "titulo": "Seletiva de Futsal 2027.1",
        "local": "Ginásio do DEFIS",
        "data_hora": AGORA + timedelta(days=7),
        "limite": 10,
        "modalidade": ModalidadeSeletiva.MISTO,
    }
    return DadosSeletiva(**(padrao | campos))


@pytest.fixture
def criar_seletiva(seletivas, tecnico):
    def _criar(
        dias: float = 7,
        limite: int = 10,
        modalidade: ModalidadeSeletiva = ModalidadeSeletiva.MISTO,
        email_tecnico: str | None = None,
        **campos,
    ):
        dados = dados_seletiva(
            data_hora=AGORA + timedelta(days=dias), limite=limite, modalidade=modalidade, **campos
        )
        return seletivas.criar(email_tecnico or tecnico.email, dados)

    return _criar
