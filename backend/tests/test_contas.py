import pytest
from sqlalchemy import select

from tests.conftest import SENHA
from unidraft.db.tabelas import UsuarioTabela
from unidraft.erros import ErroAutenticacao, ErroRegraNegocio, ErroValidacao
from unidraft.modelos import Funcao, Modalidade


def test_cadastro_guarda_hash_e_nao_a_senha(contas, sessao):
    usuario = contas.cadastrar(
        "Maria Souza", "Maria.Souza@ufrpe.br", SENHA, Modalidade.FEMININO, Funcao.ATLETA
    )

    linha = sessao.scalar(select(UsuarioTabela))
    assert usuario.id == linha.id
    assert linha.email == "maria.souza@ufrpe.br"
    assert linha.senha_hash != SENHA
    assert linha.senha_hash.startswith("$2b$")


def test_email_duplicado_nao_diferencia_maiusculas(contas):
    contas.cadastrar(
        "Maria Souza", "maria.souza@ufrpe.br", SENHA, Modalidade.FEMININO, Funcao.ATLETA
    )
    with pytest.raises(ErroRegraNegocio, match="já está cadastrado"):
        contas.cadastrar(
            "Outra Maria", "Maria.Souza@UFRPE.br", SENHA, Modalidade.FEMININO, Funcao.ATLETA
        )
    assert not contas.email_disponivel("MARIA.SOUZA@ufrpe.br")


def test_cadastro_valida_dados(contas):
    with pytest.raises(ErroValidacao):
        contas.cadastrar("Maria", "maria@gmail.com", SENHA, Modalidade.FEMININO, Funcao.ATLETA)
    with pytest.raises(ErroValidacao):
        contas.cadastrar("Maria", "maria@ufrpe.br", "fraca", Modalidade.FEMININO, Funcao.ATLETA)


def test_login_aceita_email_com_maiusculas(contas, atleta):
    assert contas.autenticar("Maria.Atleta@UFRPE.br", SENHA).email == atleta.email


@pytest.mark.parametrize(
    ("email", "senha"), [("maria.atleta@ufrpe.br", "Errada@123"), ("ninguem@ufrpe.br", SENHA)]
)
def test_login_recusa_com_mensagem_generica(contas, atleta, email, senha):
    with pytest.raises(ErroAutenticacao, match="E-mail ou senha incorretos"):
        contas.autenticar(email, senha)


def test_alterar_senha_exige_senha_atual(contas, atleta):
    with pytest.raises(ErroAutenticacao):
        contas.alterar_senha(atleta.email, "Errada@123", "NovaSenha#1")

    contas.alterar_senha(atleta.email, SENHA, "NovaSenha#1")
    contas.autenticar(atleta.email, "NovaSenha#1")
    with pytest.raises(ErroAutenticacao):
        contas.autenticar(atleta.email, SENHA)


def test_definir_esporte_desconhecido(contas, atleta):
    with pytest.raises(ErroValidacao, match="Esporte desconhecido"):
        contas.definir_esporte(atleta.email, "Quadribol")


def test_atualizar_nome_e_modalidade(contas, atleta):
    contas.atualizar_nome(atleta.email, "  Maria   Clara ")
    contas.atualizar_modalidade(atleta.email, Modalidade.FEMININO)
    usuario = contas.obter(atleta.email)
    assert (usuario.nome, usuario.modalidade) == ("Maria Clara", Modalidade.FEMININO)


def test_excluir_conta_exige_senha(contas, atleta):
    with pytest.raises(ErroAutenticacao):
        contas.excluir_conta(atleta.email, "Errada@123")
    contas.excluir_conta(atleta.email, SENHA)
    assert contas.email_disponivel(atleta.email)


def test_excluir_atleta_remove_inscricoes(contas, seletivas, atleta, criar_seletiva, notificador):
    seletiva = criar_seletiva()
    seletivas.inscrever(atleta.email, seletiva.id)

    contas.excluir_conta(atleta.email, SENHA)

    assert seletivas.listar_do_tecnico(seletiva.email_tecnico)[0].inscritos == []
    assert "cancelou" in notificador.enviados[-1].corpo


def test_excluir_tecnico_cancela_seletivas_futuras(
    contas, seletivas, tecnico, atleta, criar_seletiva, notificador
):
    seletiva = criar_seletiva()
    seletivas.inscrever(atleta.email, seletiva.id)

    contas.excluir_conta(tecnico.email, SENHA)

    assert seletivas.listar_disponiveis(atleta.email) == []
    assert notificador.enviados[-1].destinatarios == [atleta.email]
    assert "cancelada" in notificador.enviados[-1].assunto
