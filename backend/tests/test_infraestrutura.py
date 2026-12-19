"""Testes de persistência, hash de senha, notificação por e-mail e configuração."""

import smtplib
from datetime import datetime
from pathlib import Path
from typing import ClassVar

import pytest

from unidraft.config import DIRETORIO_BACKEND, carregar_config
from unidraft.modelos import Funcao, Modalidade, ModalidadeSeletiva, Seletiva, Usuario
from unidraft.notificacoes import NotificadorNulo, NotificadorSmtp, criar_notificador
from unidraft.repositorios import ArquivoJson, RepositorioSeletivas, RepositorioUsuarios


def test_repositorio_usuarios_ida_e_volta(tmp_path):
    repo = RepositorioUsuarios(tmp_path / "sub" / "usuarios.json")
    usuario = Usuario(
        "Ana Lima", "ana.lima@ufrpe.br", "hash", Modalidade.FEMININO, Funcao.ATLETA, "Judô"
    )

    repo.salvar(usuario)
    repo.salvar(usuario)  # salvar de novo atualiza, não duplica

    assert repo.listar() == [usuario]
    assert repo.obter("ANA.LIMA@ufrpe.br") == usuario
    repo.remover("ana.lima@ufrpe.br")
    assert repo.listar() == []


def test_repositorio_seletivas_ida_e_volta(tmp_path):
    repo = RepositorioSeletivas(tmp_path / "seletivas.json")
    seletiva = Seletiva(
        1, "Futsal", ModalidadeSeletiva.MISTO, datetime(2027, 5, 1, 9, 30), 10, "t@ufrpe.br"
    )
    repo.salvar(seletiva)
    assert repo.obter(1) == seletiva
    assert repo.proximo_id() == 2


def test_arquivo_vazio_ou_inexistente(tmp_path):
    vazio = tmp_path / "vazio.json"
    vazio.write_text("")
    assert ArquivoJson(vazio).ler() == []
    assert ArquivoJson(tmp_path / "nao_existe.json").ler() == []


def test_gravacao_com_falha_preserva_o_arquivo_original(tmp_path):
    arquivo = ArquivoJson(tmp_path / "dados.json")
    arquivo.gravar([{"ok": True}])

    with pytest.raises(TypeError):
        arquivo.gravar([{"invalido": object()}])

    assert arquivo.ler() == [{"ok": True}]
    assert list(tmp_path.iterdir()) == [tmp_path / "dados.json"]  # sem temporários sobrando


def test_hash_de_senha(hasher):
    senha_hash = hasher.gerar_hash("Senha@123")
    assert senha_hash != hasher.gerar_hash("Senha@123")  # salt diferente a cada vez
    assert hasher.verificar("Senha@123", senha_hash)
    assert not hasher.verificar("senha@123", senha_hash)
    assert not hasher.verificar("Senha@123", None)
    assert not hasher.verificar("Senha@123", "hash-corrompido")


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


def test_config_sem_email_usa_notificador_nulo(monkeypatch):
    for nome in ("UNIDRAFT_SMTP_USUARIO", "UNIDRAFT_SMTP_SENHA", "UNIDRAFT_DIRETORIO_DADOS"):
        monkeypatch.delenv(nome, raising=False)
    monkeypatch.setattr("unidraft.config.load_dotenv", lambda *_: None)

    config = carregar_config()

    assert config.diretorio_dados == DIRETORIO_BACKEND / "data"
    assert isinstance(criar_notificador(config), NotificadorNulo)


def test_config_com_email(monkeypatch, tmp_path):
    monkeypatch.setattr("unidraft.config.load_dotenv", lambda *_: None)
    monkeypatch.setenv("UNIDRAFT_SMTP_USUARIO", "conta@gmail.com")
    monkeypatch.setenv("UNIDRAFT_SMTP_SENHA", "segredo")
    monkeypatch.setenv("UNIDRAFT_DIRETORIO_DADOS", str(tmp_path))

    config = carregar_config()

    assert config.diretorio_dados == Path(tmp_path)
    assert config.email_remetente == "conta@gmail.com"
    assert isinstance(criar_notificador(config), NotificadorSmtp)
