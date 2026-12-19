"""Testes de banco, migrações, hash de senha, tokens, e-mail e configuração."""

import smtplib
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import ClassVar

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import inspect, select

from tests.conftest import AGORA, SENHA
from unidraft.api.tokens import GerenciadorTokens
from unidraft.config import DIRETORIO_BACKEND, carregar_config
from unidraft.db.conexao import aplicar_migracoes, criar_engine
from unidraft.db.tabelas import Base, InscricaoTabela
from unidraft.erros import ErroAutenticacao, ErroRegraNegocio
from unidraft.modelos import Funcao, Modalidade, ModalidadeSeletiva, Seletiva, Usuario
from unidraft.notificacoes import NotificadorNulo, NotificadorSmtp, criar_notificador
from unidraft.repositorios import RepositorioSeletivas, RepositorioUsuarios
from unidraft.servicos import ServicoSeletivas
from unidraft.tempo import FUSO_LOCAL

# ------------------------------------------------------------ repositórios


def test_repositorio_usuarios_ida_e_volta(repo_usuarios):
    usuario = Usuario("Ana Lima", "Ana.Lima@ufrpe.br", "hash", Modalidade.FEMININO, Funcao.ATLETA)

    repo_usuarios.salvar(usuario)
    usuario.esporte = "Judô"
    repo_usuarios.salvar(usuario)  # com id: atualiza, não duplica

    salvo = repo_usuarios.obter("ANA.LIMA@ufrpe.br")
    assert salvo == Usuario(
        "Ana Lima",
        "ana.lima@ufrpe.br",
        "hash",
        Modalidade.FEMININO,
        Funcao.ATLETA,
        "Judô",
        usuario.id,
    )
    assert repo_usuarios.obter_por_id(usuario.id) == salvo
    repo_usuarios.remover("ana.lima@ufrpe.br")
    assert repo_usuarios.obter("ana.lima@ufrpe.br") is None


def test_repositorio_seletivas_ida_e_volta(repo_seletivas, tecnico, atleta):
    data = datetime(2027, 5, 1, 9, 30, tzinfo=FUSO_LOCAL)
    seletiva = Seletiva("Futsal", ModalidadeSeletiva.MISTO, data, 10, tecnico.email)
    repo_seletivas.salvar(seletiva)
    seletiva.inscritos.append(atleta.email)
    repo_seletivas.salvar(seletiva)

    lida = repo_seletivas.obter(seletiva.id)
    assert lida.inscritos == [atleta.email]
    assert lida.nome_tecnico == "João Técnico"
    # Volta em UTC, mas é o mesmo instante.
    assert lida.data_hora == data
    assert lida.data_hora.tzinfo == UTC
    assert lida.data_formatada() == "01/05/2027 às 09:30"


def test_excluir_usuario_apaga_inscricoes_no_banco(
    repo_usuarios, repo_seletivas, sessao, tecnico, atleta
):
    seletiva = Seletiva(
        "Futsal", ModalidadeSeletiva.MISTO, AGORA + timedelta(days=1), 5, tecnico.email
    )
    seletiva.inscritos.append(atleta.email)
    repo_seletivas.salvar(seletiva)

    repo_usuarios.remover(atleta.email)
    repo_usuarios.remover(tecnico.email)

    assert sessao.scalars(select(InscricaoTabela)).all() == []
    restante = repo_seletivas.obter(seletiva.id)
    assert (restante.inscritos, restante.email_tecnico) == ([], "")


def test_id_de_conta_excluida_nunca_e_reaproveitado(contas):
    primeiro = contas.cadastrar(
        "Ana Lima", "ana@ufrpe.br", SENHA, Modalidade.FEMININO, Funcao.ATLETA
    )
    contas.excluir_conta("ana@ufrpe.br", SENHA)
    segundo = contas.cadastrar(
        "Bia Lima", "bia@ufrpe.br", SENHA, Modalidade.FEMININO, Funcao.ATLETA
    )
    assert segundo.id > primeiro.id


def test_data_sem_fuso_e_recusada_pelo_banco(repo_seletivas, tecnico):
    seletiva = Seletiva("Futsal", ModalidadeSeletiva.MISTO, datetime(2027, 5, 1), 5, tecnico.email)
    with pytest.raises(Exception, match="fuso horário"):
        repo_seletivas.salvar(seletiva)


def test_data_sem_fuso_no_servico_vira_horario_de_recife(seletivas, tecnico):
    seletiva = seletivas.criar(
        tecnico.email, datetime(2027, 5, 1, 9, 0), 5, ModalidadeSeletiva.MISTO
    )
    assert seletiva.data_hora == datetime(2027, 5, 1, 12, 0, tzinfo=UTC)


# --------------------------------------------------------------- migrações


def test_migracoes_criam_o_mesmo_esquema_dos_modelos(tmp_path):
    url = f"sqlite:///{tmp_path / 'migrado.db'}"
    aplicar_migracoes(url)

    engine = criar_engine(url)
    with engine.connect() as conexao:
        diferencas = compare_metadata(MigrationContext.configure(conexao), Base.metadata)
        tabelas = set(inspect(conexao).get_table_names())
    engine.dispose()

    assert diferencas == []
    assert {"usuarios", "seletivas", "inscricoes", "alembic_version"} <= tabelas


# ------------------------------------------------------------- concorrência


def test_duas_inscricoes_simultaneas_nao_estouram_o_limite(
    engine, fabrica_sessoes, hasher, notificador
):
    """A segunda inscrição espera a primeira terminar e então vê a seletiva lotada."""
    if engine.dialect.name != "postgresql":
        pytest.skip("O bloqueio de linha (SELECT ... FOR UPDATE) só existe no PostgreSQL.")

    def servico(sessao):
        return ServicoSeletivas(
            RepositorioSeletivas(sessao), RepositorioUsuarios(sessao), notificador, lambda: AGORA
        )

    with fabrica_sessoes() as sessao:
        usuarios = RepositorioUsuarios(sessao)
        for email, funcao in [
            ("tec@ufrpe.br", Funcao.TECNICO),
            ("a@ufrpe.br", Funcao.ATLETA),
            ("b@ufrpe.br", Funcao.ATLETA),
        ]:
            usuarios.salvar(
                Usuario("Fulano", email, "hash", Modalidade.MASCULINO, funcao, "Futsal")
            )
        seletiva = servico(sessao).criar(
            "tec@ufrpe.br", AGORA + timedelta(days=1), 1, ModalidadeSeletiva.MISTO
        )
        sessao.commit()

    erros = []

    def inscrever_b():
        with fabrica_sessoes() as sessao_b:
            try:
                servico(sessao_b).inscrever("b@ufrpe.br", seletiva.id)
                sessao_b.commit()
            except ErroRegraNegocio as erro:
                erros.append(str(erro))

    with fabrica_sessoes() as sessao_a:
        servico(sessao_a).inscrever("a@ufrpe.br", seletiva.id)  # trava a seletiva
        concorrente = threading.Thread(target=inscrever_b)
        concorrente.start()
        time.sleep(0.5)
        assert concorrente.is_alive(), "a segunda inscrição deveria estar esperando o bloqueio"
        sessao_a.commit()  # libera
    concorrente.join(timeout=5)

    assert erros == ["Esta seletiva está lotada."]
    with fabrica_sessoes() as sessao:
        assert RepositorioSeletivas(sessao).obter(seletiva.id).inscritos == ["a@ufrpe.br"]


# --------------------------------------------------------- senhas e tokens


def test_hash_de_senha(hasher):
    senha_hash = hasher.gerar_hash("Senha@123")
    assert senha_hash != hasher.gerar_hash("Senha@123")  # salt diferente a cada vez
    assert hasher.verificar("Senha@123", senha_hash)
    assert not hasher.verificar("senha@123", senha_hash)
    assert not hasher.verificar("Senha@123", None)
    assert not hasher.verificar("Senha@123", "hash-corrompido")


def test_token_ida_e_volta_e_expiracao(relogio):
    tokens = GerenciadorTokens("segredo-de-teste-com-tamanho-suficiente", 30, relogio)
    usuario = Usuario("Ana Lima", "ana@ufrpe.br", "h", Modalidade.FEMININO, Funcao.ATLETA, id=7)
    token = tokens.criar(usuario)

    assert tokens.ler(token) == 7
    relogio.avancar(minutes=31)
    with pytest.raises(ErroAutenticacao, match="expirada"):
        tokens.ler(token)


@pytest.mark.parametrize("token", ["", "nao-e-um-jwt", "a.b.c"])
def test_token_malformado(relogio, token):
    with pytest.raises(ErroAutenticacao):
        GerenciadorTokens("segredo-de-teste-com-tamanho-suficiente", 30, relogio).ler(token)


def test_token_assinado_com_outro_segredo(relogio):
    usuario = Usuario("Ana Lima", "ana@ufrpe.br", "h", Modalidade.FEMININO, Funcao.ATLETA, id=7)
    token = GerenciadorTokens("um-segredo-de-teste-com-tamanho-ok", 30, relogio).criar(usuario)
    with pytest.raises(ErroAutenticacao):
        GerenciadorTokens("outro-segredo-de-teste-com-tamanho", 30, relogio).ler(token)


# ------------------------------------------------------------------ e-mail


class SmtpFalso:
    instancias: ClassVar[list["SmtpFalso"]] = []

    def __init__(self, host, porta, timeout):
        self.mensagens = []
        SmtpFalso.instancias.append(self)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def login(self, usuario, senha):
        if senha != "certa":
            raise smtplib.SMTPAuthenticationError(535, b"recusado")

    def send_message(self, mensagem):
        self.mensagens.append(mensagem)


@pytest.fixture
def smtp_falso(monkeypatch):
    SmtpFalso.instancias = []
    monkeypatch.setattr(smtplib, "SMTP_SSL", SmtpFalso)
    return SmtpFalso


def test_smtp_envia_uma_mensagem_por_destinatario(smtp_falso):
    notificador = NotificadorSmtp("smtp", 465, "u", "certa", "unidraft@exemplo.com")

    assert notificador.enviar(["a@ufrpe.br", "b@ufrpe.br"], "Assunto", "Corpo")

    mensagens = smtp_falso.instancias[0].mensagens
    assert [m.get_all("To") for m in mensagens] == [["a@ufrpe.br"], ["b@ufrpe.br"]]


def test_smtp_com_falha_devolve_false(smtp_falso):
    notificador = NotificadorSmtp("smtp", 465, "u", "errada", "unidraft@exemplo.com")
    assert notificador.enviar(["a@ufrpe.br"], "Assunto", "Corpo") is False


# ------------------------------------------------------------ configuração

VARIAVEIS = (
    "UNIDRAFT_SMTP_USUARIO",
    "UNIDRAFT_SMTP_SENHA",
    "UNIDRAFT_DIRETORIO_DADOS",
    "UNIDRAFT_DATABASE_URL",
    "UNIDRAFT_CORS_ORIGENS",
)


@pytest.fixture
def ambiente_limpo(monkeypatch):
    for nome in VARIAVEIS:
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setattr("unidraft.config.load_dotenv", lambda *_: None)
    return monkeypatch


def test_config_padrao(ambiente_limpo):
    config = carregar_config()

    assert config.diretorio_dados == DIRETORIO_BACKEND / "data"
    assert (
        config.database_url
        == f"sqlite:///{(DIRETORIO_BACKEND / 'data' / 'unidraft.db').as_posix()}"
    )
    assert config.cors_origens == ("http://localhost:5173",)
    assert isinstance(criar_notificador(config), NotificadorNulo)


def test_config_personalizada(ambiente_limpo, tmp_path):
    ambiente_limpo.setenv("UNIDRAFT_SMTP_USUARIO", "conta@gmail.com")
    ambiente_limpo.setenv("UNIDRAFT_SMTP_SENHA", "segredo")
    ambiente_limpo.setenv("UNIDRAFT_DATABASE_URL", "postgresql+psycopg://u:s@db/unidraft")
    ambiente_limpo.setenv("UNIDRAFT_CORS_ORIGENS", "https://unidraft.app, http://localhost:3000")

    config = carregar_config()

    assert config.database_url == "postgresql+psycopg://u:s@db/unidraft"
    assert config.cors_origens == ("https://unidraft.app", "http://localhost:3000")
    assert config.email_remetente == "conta@gmail.com"
    assert isinstance(criar_notificador(config), NotificadorSmtp)
