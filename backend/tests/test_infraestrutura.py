"""Testes de banco, migrações, hash de senha, tokens, e-mail e configuração."""

import json
import smtplib
import threading
import time
from datetime import UTC, datetime, timedelta
from typing import ClassVar

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config as ConfigAlembic
from alembic.migration import MigrationContext
from sqlalchemy import inspect, select, text

from tests.conftest import AGORA, SEGREDO, SENHA, dados_seletiva
from unidraft.__main__ import main
from unidraft.config import DIRETORIO_BACKEND, carregar_config
from unidraft.db.conexao import aplicar_migracoes, criar_engine
from unidraft.db.tabelas import Base, InscricaoTabela
from unidraft.erros import ErroAutenticacao
from unidraft.modelos import (
    Funcao,
    Inscricao,
    Modalidade,
    ModalidadeSeletiva,
    Resultado,
    Seletiva,
    StatusConta,
    StatusInscricao,
    Usuario,
)
from unidraft.notificacoes import NotificadorNulo, NotificadorSmtp, criar_notificador
from unidraft.repositorios import RepositorioSeletivas, RepositorioUsuarios
from unidraft.servicos import ServicoSeletivas
from unidraft.tempo import FUSO_LOCAL
from unidraft.tokens import Finalidade, GerenciadorTokens

# ------------------------------------------------------------ repositórios


def nova_seletiva(email_tecnico: str, data_hora: datetime, limite: int = 10) -> Seletiva:
    return Seletiva(
        titulo="Seletiva de Futsal",
        esporte="Futsal",
        modalidade=ModalidadeSeletiva.MISTO,
        local="Ginásio",
        data_hora=data_hora,
        prazo_inscricao=data_hora,
        limite=limite,
        email_tecnico=email_tecnico,
    )


def test_repositorio_usuarios_ida_e_volta(repo_usuarios):
    usuario = Usuario("Ana Lima", "Ana.Lima@ufrpe.br", "hash", Modalidade.FEMININO, Funcao.ATLETA)

    repo_usuarios.salvar(usuario)
    usuario.esporte, usuario.periodo, usuario.curso = "Judô", 4, "Agronomia"
    repo_usuarios.salvar(usuario)  # com id: atualiza, não duplica

    salvo = repo_usuarios.obter("ANA.LIMA@ufrpe.br")
    assert salvo.email == "ana.lima@ufrpe.br"
    assert (salvo.esporte, salvo.periodo, salvo.curso) == ("Judô", 4, "Agronomia")
    assert (salvo.status, salvo.email_confirmado) == (StatusConta.ATIVA, True)
    assert salvo.criado_em is not None
    assert repo_usuarios.obter_por_id(usuario.id) == salvo
    assert repo_usuarios.listar(funcao=Funcao.ATLETA) == [salvo]
    repo_usuarios.remover("ana.lima@ufrpe.br")
    assert repo_usuarios.obter("ana.lima@ufrpe.br") is None


def test_repositorio_seletivas_ida_e_volta(repo_seletivas, tecnico, atleta):
    data = datetime(2027, 5, 1, 9, 30, tzinfo=FUSO_LOCAL)
    seletiva = nova_seletiva(tecnico.email, data)
    seletiva.criterios = ["Técnica", "Tática"]
    repo_seletivas.salvar(seletiva)
    seletiva.inscricoes.append(Inscricao(atleta.email, nome_atleta=atleta.nome))
    repo_seletivas.salvar(seletiva)
    assert seletiva.inscricoes[0].id is not None  # o id volta para o objeto

    inscricao = seletiva.inscricoes[0]
    inscricao.resultado, inscricao.notas = Resultado.APROVADO, {"Técnica": 9.5, "Tática": 8}
    repo_seletivas.salvar(seletiva)

    lida = repo_seletivas.obter(seletiva.id)
    assert lida.nome_tecnico == "João Técnico"
    assert lida.criterios == ["Técnica", "Tática"]
    [inscricao] = lida.inscricoes
    assert (inscricao.email_atleta, inscricao.nome_atleta) == (atleta.email, "Maria Atleta")
    assert (inscricao.resultado, inscricao.notas) == (
        Resultado.APROVADO,
        {"Técnica": 9.5, "Tática": 8},
    )
    # Volta em UTC, mas é o mesmo instante.
    assert lida.data_hora == data
    assert lida.data_hora.tzinfo == UTC
    assert lida.data_formatada() == "01/05/2027 às 09:30"


def test_lista_de_espera_mantem_a_ordem_de_chegada(repo_seletivas, tecnico, criar_usuario):
    seletiva = repo_seletivas.salvar(nova_seletiva(tecnico.email, AGORA + timedelta(days=1), 1))
    for email in ["c@ufrpe.br", "a@ufrpe.br", "b@ufrpe.br"]:
        criar_usuario(email)
        status = StatusInscricao.ESPERA if seletiva.inscricoes else StatusInscricao.CONFIRMADA
        seletiva.inscricoes.append(Inscricao(email, status=status))
        repo_seletivas.salvar(seletiva)

    lida = repo_seletivas.obter(seletiva.id)
    assert [i.email_atleta for i in lida.lista_espera] == ["a@ufrpe.br", "b@ufrpe.br"]


def test_excluir_usuario_apaga_inscricoes_no_banco(
    repo_usuarios, repo_seletivas, sessao, tecnico, atleta
):
    seletiva = nova_seletiva(tecnico.email, AGORA + timedelta(days=1), 5)
    seletiva.inscricoes.append(Inscricao(atleta.email))
    repo_seletivas.salvar(seletiva)

    repo_usuarios.remover(atleta.email)
    repo_usuarios.remover(tecnico.email)

    assert sessao.scalars(select(InscricaoTabela)).all() == []
    restante = repo_seletivas.obter(seletiva.id)
    assert (restante.inscricoes, restante.email_tecnico) == ([], "")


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
    with pytest.raises(Exception, match="fuso horário"):
        repo_seletivas.salvar(nova_seletiva(tecnico.email, datetime(2027, 5, 1)))


def test_banco_recusa_prazo_depois_da_seletiva(repo_seletivas, tecnico):
    seletiva = nova_seletiva(tecnico.email, AGORA + timedelta(days=1))
    seletiva.prazo_inscricao = seletiva.data_hora + timedelta(hours=1)
    with pytest.raises(Exception, match=r"(?i)check|prazo"):
        repo_seletivas.salvar(seletiva)


# --------------------------------------------------------------- migrações


def alembic_config(url: str) -> ConfigAlembic:
    config = ConfigAlembic(str(DIRETORIO_BACKEND / "alembic.ini"))
    config.attributes["url"] = url
    config.attributes["configurar_log"] = False
    return config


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


def test_migracao_da_fase_2_preserva_os_dados(tmp_path):
    """Um banco da versão 3.0 (com dados) é atualizado sem perder nada."""
    url = f"sqlite:///{tmp_path / 'antigo.db'}"
    config = alembic_config(url)
    command.upgrade(config, "5191886bfe7f")  # esquema da versão 3.0

    engine = criar_engine(url)
    with engine.begin() as conexao:
        quando = "'2027-03-01 12:00:00.000000'"
        conexao.execute(
            text(
                "INSERT INTO usuarios (id, nome, email, senha_hash, modalidade, funcao, esporte,"
                " criado_em) VALUES"
                f" (1, 'João', 'joao@ufrpe.br', 'h', 'Masculino', 'Técnico', 'Vôlei', {quando}),"
                f" (2, 'Maria', 'maria@ufrpe.br', 'h', 'Feminino', 'Atleta', 'Vôlei', {quando})"
            )
        )
        conexao.execute(
            text(
                "INSERT INTO seletivas (id, esporte, modalidade, data_hora, limite, status,"
                " tecnico_id, criada_em) VALUES"
                f" (1, 'Vôlei', 'Misto', '2027-05-01 12:00:00.000000', 10, 'aberta', 1, {quando})"
            )
        )
        conexao.execute(
            text(
                "INSERT INTO inscricoes (seletiva_id, atleta_id, criada_em)"
                f" VALUES (1, 2, {quando})"
            )
        )

    command.upgrade(config, "head")

    with engine.connect() as conexao:
        seletiva = conexao.execute(
            text(
                "SELECT titulo, local, status, criterios, prazo_inscricao, data_hora FROM seletivas"
            )
        ).one()
        usuario = conexao.execute(
            text("SELECT status, email_confirmado FROM usuarios WHERE id = 1")
        ).one()
        inscricao = conexao.execute(text("SELECT status, notas FROM inscricoes")).one()
    engine.dispose()

    assert seletiva.titulo == "Seletiva de Vôlei"
    assert seletiva.local == "A definir"
    assert seletiva.status == "aberta"
    assert json.loads(seletiva.criterios) == ["Desempenho geral"]
    assert seletiva.prazo_inscricao == seletiva.data_hora
    assert tuple(usuario) == ("ativa", 1)  # contas antigas continuam funcionando
    assert inscricao.status == "confirmada"
    assert json.loads(inscricao.notas) == {}

    command.downgrade(config, "5191886bfe7f")  # e o caminho de volta também funciona


# ------------------------------------------------------------- concorrência


def test_duas_inscricoes_simultaneas_nao_estouram_o_limite(
    engine, fabrica_sessoes, hasher, notificador
):
    """A segunda inscrição espera a primeira terminar e então vai para a lista de espera."""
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
            "tec@ufrpe.br", dados_seletiva(data_hora=AGORA + timedelta(days=1), limite=1)
        )
        sessao.commit()

    status_de_b = []

    def inscrever_b():
        with fabrica_sessoes() as sessao_b:
            resultado = servico(sessao_b).inscrever("b@ufrpe.br", seletiva.id)
            sessao_b.commit()
            status_de_b.append(resultado.inscricao.status)

    with fabrica_sessoes() as sessao_a:
        servico(sessao_a).inscrever("a@ufrpe.br", seletiva.id)  # trava a seletiva
        concorrente = threading.Thread(target=inscrever_b)
        concorrente.start()
        time.sleep(0.5)
        assert concorrente.is_alive(), "a segunda inscrição deveria estar esperando o bloqueio"
        sessao_a.commit()  # libera
    concorrente.join(timeout=5)

    assert status_de_b == [StatusInscricao.ESPERA]
    with fabrica_sessoes() as sessao:
        lida = RepositorioSeletivas(sessao).obter(seletiva.id)
        assert [i.email_atleta for i in lida.confirmadas] == ["a@ufrpe.br"]


# --------------------------------------------------------- senhas e tokens


def test_hash_de_senha(hasher):
    senha_hash = hasher.gerar_hash("Senha@123")
    assert senha_hash != hasher.gerar_hash("Senha@123")  # salt diferente a cada vez
    assert hasher.verificar("Senha@123", senha_hash)
    assert not hasher.verificar("senha@123", senha_hash)
    assert not hasher.verificar("Senha@123", None)
    assert not hasher.verificar("Senha@123", "hash-corrompido")


USUARIO = Usuario("Ana Lima", "ana@ufrpe.br", "hash", Modalidade.FEMININO, Funcao.ATLETA, id=7)


def test_token_ida_e_volta_e_expiracao(relogio):
    tokens = GerenciadorTokens(SEGREDO, relogio)
    token = tokens.criar(USUARIO, Finalidade.ACESSO, timedelta(minutes=30))

    lido = tokens.ler(token, Finalidade.ACESSO)
    assert lido.id_usuario == 7 and lido.pertence_a(USUARIO)
    relogio.avancar(minutes=31)
    with pytest.raises(ErroAutenticacao):
        tokens.ler(token, Finalidade.ACESSO)


def test_token_nao_serve_para_outra_finalidade(relogio):
    tokens = GerenciadorTokens(SEGREDO, relogio)
    token = tokens.criar(USUARIO, Finalidade.REDEFINIR_SENHA, timedelta(minutes=30))
    with pytest.raises(ErroAutenticacao):
        tokens.ler(token, Finalidade.ACESSO)


def test_token_deixa_de_pertencer_quando_a_senha_muda(relogio):
    tokens = GerenciadorTokens(SEGREDO, relogio)
    lido = tokens.ler(
        tokens.criar(USUARIO, Finalidade.ACESSO, timedelta(minutes=30)), Finalidade.ACESSO
    )
    outro_hash = Usuario(
        "Ana Lima", "ana@ufrpe.br", "novo", Modalidade.FEMININO, Funcao.ATLETA, id=7
    )
    assert not lido.pertence_a(outro_hash)


@pytest.mark.parametrize("token", ["", "nao-e-um-jwt", "a.b.c"])
def test_token_malformado(relogio, token):
    with pytest.raises(ErroAutenticacao):
        GerenciadorTokens(SEGREDO, relogio).ler(token, Finalidade.ACESSO)


def test_token_assinado_com_outro_segredo(relogio):
    token = GerenciadorTokens(SEGREDO, relogio).criar(
        USUARIO, Finalidade.ACESSO, timedelta(minutes=30)
    )
    with pytest.raises(ErroAutenticacao):
        GerenciadorTokens("outro-segredo-de-teste-com-tamanho", relogio).ler(
            token, Finalidade.ACESSO
        )


# ---------------------------------------------------- comandos de administração


@pytest.fixture
def banco_em_arquivo(tmp_path, monkeypatch):
    url = f"sqlite:///{tmp_path / 'cli.db'}"
    monkeypatch.setenv("UNIDRAFT_DATABASE_URL", url)
    for nome in ("UNIDRAFT_SMTP_USUARIO", "UNIDRAFT_SMTP_SENHA"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setattr("unidraft.config.load_dotenv", lambda *_: None)
    return url


def test_comandos_de_administracao(banco_em_arquivo, monkeypatch, capsys):
    assert main(["migrar"]) == 0

    monkeypatch.setenv("UNIDRAFT_SENHA_COORDENACAO", SENHA)
    argumentos = ["criar-coordenacao", "--nome", "Carla Souza", "--email", "carla@ufrpe.br"]
    assert main(argumentos) == 0
    assert "carla@ufrpe.br" in capsys.readouterr().out

    assert main(argumentos) == 1  # o mesmo e-mail de novo
    assert "já está cadastrado" in capsys.readouterr().err

    assert main(["enviar-lembretes"]) == 0
    assert "0 seletiva(s)" in capsys.readouterr().out

    engine = criar_engine(banco_em_arquivo)
    with engine.connect() as conexao:
        funcao = conexao.execute(text("SELECT funcao FROM usuarios")).scalar_one()
    engine.dispose()
    assert funcao == "Coordenação"


def test_exportar_openapi_sem_tocar_no_banco(banco_em_arquivo, tmp_path, capsys):
    destino = tmp_path / "openapi.json"
    assert main(["exportar-openapi", str(destino)]) == 0
    assert str(destino) in capsys.readouterr().out

    contrato = json.loads(destino.read_text(encoding="utf-8"))
    assert contrato["info"]["title"] == "Unidraft API"
    assert "/seletivas/{id_seletiva}/inscricoes/{id_inscricao}/avaliacao" in contrato["paths"]
    assert "SeletivaSaida" in contrato["components"]["schemas"]
    assert not (tmp_path / "cli.db").exists()  # o banco configurado nem é aberto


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
