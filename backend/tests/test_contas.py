"""Regras de conta: cadastro, login, confirmação de e-mail, senha e perfil."""

from dataclasses import replace

import pytest

from tests.conftest import SENHA
from unidraft.erros import (
    ErroAutenticacao,
    ErroPermissao,
    ErroRegraNegocio,
    ErroValidacao,
)
from unidraft.modelos import Funcao, Modalidade, StatusConta
from unidraft.servicos import ServicoContas

NOVA_SENHA = "Outra#2027"


def cadastrar(contas, email="ana.lima@ufrpe.br", funcao=Funcao.ATLETA):
    return contas.cadastrar("Ana Lima", email, SENHA, Modalidade.FEMININO, funcao)


@pytest.fixture
def contas_com_confirmacao(contas: ServicoContas) -> ServicoContas:
    contas.opcoes = replace(contas.opcoes, exigir_confirmacao_email=True)
    return contas


# ------------------------------------------------------------------ cadastro


def test_cadastro_normaliza_email_e_guarda_hash(contas, hasher):
    usuario = cadastrar(contas, email="  Ana.Lima@UFRPE.br ")

    assert usuario.email == "ana.lima@ufrpe.br"
    assert usuario.senha_hash != SENHA and hasher.verificar(SENHA, usuario.senha_hash)
    assert (usuario.status, usuario.email_confirmado) == (StatusConta.ATIVA, True)
    assert not contas.email_disponivel("ana.lima@ufrpe.br")


def test_email_duplicado(contas):
    cadastrar(contas)
    with pytest.raises(ErroRegraNegocio, match="já está cadastrado"):
        cadastrar(contas, email="ANA.LIMA@ufrpe.br")


def test_tecnico_comeca_pendente(contas):
    assert cadastrar(contas, funcao=Funcao.TECNICO).status is StatusConta.PENDENTE


def test_nao_e_possivel_se_cadastrar_como_coordenacao(contas):
    with pytest.raises(ErroPermissao):
        cadastrar(contas, funcao=Funcao.COORDENACAO)


def test_coordenacao_e_criada_pelo_administrador(coordenador):
    assert coordenador.eh_coordenacao and coordenador.ativo


# --------------------------------------------------------------------- login


def test_login_com_senha_errada_ou_email_inexistente(contas):
    cadastrar(contas)
    for email, senha in [("ana.lima@ufrpe.br", "Errada#123"), ("ninguem@ufrpe.br", SENHA)]:
        with pytest.raises(ErroAutenticacao, match="E-mail ou senha incorretos"):
            contas.autenticar(email, senha)


def test_sessao_ida_e_volta(contas):
    usuario = cadastrar(contas)
    token = contas.emitir_acesso(contas.autenticar("ana.lima@ufrpe.br", SENHA))
    assert contas.usuario_da_sessao(token).id == usuario.id


def test_sessao_expira(contas, relogio):
    token = contas.emitir_acesso(cadastrar(contas))
    relogio.avancar(minutes=61)
    with pytest.raises(ErroAutenticacao):
        contas.usuario_da_sessao(token)


def test_trocar_a_senha_encerra_as_sessoes_abertas(contas):
    token = contas.emitir_acesso(cadastrar(contas))
    contas.alterar_senha("ana.lima@ufrpe.br", SENHA, NOVA_SENHA)

    with pytest.raises(ErroAutenticacao):
        contas.usuario_da_sessao(token)
    contas.autenticar("ana.lima@ufrpe.br", NOVA_SENHA)


def test_alterar_senha_exige_a_atual_e_senha_forte(contas):
    cadastrar(contas)
    with pytest.raises(ErroAutenticacao):
        contas.alterar_senha("ana.lima@ufrpe.br", "Errada#123", NOVA_SENHA)
    with pytest.raises(ErroValidacao):
        contas.alterar_senha("ana.lima@ufrpe.br", SENHA, "fraca")


def test_token_de_outra_finalidade_nao_abre_sessao(contas_com_confirmacao, notificador):
    cadastrar(contas_com_confirmacao)
    token_confirmacao = notificador.ultimo_link("ana.lima@ufrpe.br")
    with pytest.raises(ErroAutenticacao):
        contas_com_confirmacao.usuario_da_sessao(token_confirmacao)


# ---------------------------------------------------------- confirmação de e-mail


def test_confirmacao_de_email(contas_com_confirmacao, notificador):
    contas = contas_com_confirmacao
    usuario = cadastrar(contas)
    assert not usuario.email_confirmado
    email = notificador.para("ana.lima@ufrpe.br")[0]
    assert "https://unidraft.app/confirmar-email?token=" in email.corpo

    with pytest.raises(ErroPermissao, match="Confirme seu e-mail"):
        contas.autenticar("ana.lima@ufrpe.br", SENHA)

    assert contas.confirmar_email(notificador.ultimo_link("ana.lima@ufrpe.br")).email_confirmado
    contas.autenticar("ana.lima@ufrpe.br", SENHA)


def test_link_de_confirmacao_expira_em_48_horas(contas_com_confirmacao, notificador, relogio):
    cadastrar(contas_com_confirmacao)
    relogio.avancar(hours=49)
    with pytest.raises(ErroAutenticacao):
        contas_com_confirmacao.confirmar_email(notificador.ultimo_link("ana.lima@ufrpe.br"))


def test_reenviar_confirmacao_nao_revela_se_o_email_existe(contas_com_confirmacao, notificador):
    contas = contas_com_confirmacao
    cadastrar(contas)
    contas.reenviar_confirmacao("ana.lima@ufrpe.br")
    contas.reenviar_confirmacao("ninguem@ufrpe.br")  # sem erro, sem e-mail
    assert [e.destinatarios for e in notificador.enviados] == [["ana.lima@ufrpe.br"]] * 2


# ---------------------------------------------------------- recuperação de senha


def test_redefinir_senha_pelo_link(contas, notificador):
    token_antigo = contas.emitir_acesso(cadastrar(contas))
    contas.solicitar_redefinicao_senha("ana.lima@ufrpe.br")
    email = notificador.para("ana.lima@ufrpe.br")[-1]
    assert "https://unidraft.app/redefinir-senha?token=" in email.corpo

    contas.redefinir_senha(notificador.ultimo_link("ana.lima@ufrpe.br"), NOVA_SENHA)

    contas.autenticar("ana.lima@ufrpe.br", NOVA_SENHA)
    with pytest.raises(ErroAutenticacao):
        contas.usuario_da_sessao(token_antigo)


def test_link_de_redefinicao_vale_uma_vez(contas, notificador):
    cadastrar(contas)
    contas.solicitar_redefinicao_senha("ana.lima@ufrpe.br")
    token = notificador.ultimo_link("ana.lima@ufrpe.br")
    contas.redefinir_senha(token, NOVA_SENHA)

    with pytest.raises(ErroAutenticacao, match="já usado"):
        contas.redefinir_senha(token, "Terceira#2027")


def test_link_de_redefinicao_expira_em_30_minutos(contas, notificador, relogio):
    cadastrar(contas)
    contas.solicitar_redefinicao_senha("ana.lima@ufrpe.br")
    relogio.avancar(minutes=31)
    with pytest.raises(ErroAutenticacao):
        contas.redefinir_senha(notificador.ultimo_link("ana.lima@ufrpe.br"), NOVA_SENHA)


def test_redefinicao_para_email_inexistente_nao_envia_nada(contas, notificador):
    contas.solicitar_redefinicao_senha("ninguem@ufrpe.br")
    assert notificador.enviados == []


def test_redefinir_senha_confirma_o_email(contas_com_confirmacao, notificador):
    contas = contas_com_confirmacao
    cadastrar(contas)
    contas.solicitar_redefinicao_senha("ana.lima@ufrpe.br")
    contas.redefinir_senha(notificador.ultimo_link("ana.lima@ufrpe.br"), NOVA_SENHA)
    contas.autenticar("ana.lima@ufrpe.br", NOVA_SENHA)


# ------------------------------------------------------------------- perfil


def test_atualizar_perfil(contas):
    cadastrar(contas)
    usuario = contas.atualizar_perfil(
        "ana.lima@ufrpe.br",
        {
            "esporte": "Vôlei",
            "curso": "Bacharelado em Sistemas de Informação",
            "periodo": 3,
            "posicao": "Levantadora",
            "altura_cm": 172,
            "experiencia": "Seleção da escola por 3 anos.",
        },
    )
    assert (usuario.esporte, usuario.periodo, usuario.altura_cm) == ("Vôlei", 3, 172)
    assert contas.obter("ana.lima@ufrpe.br") == usuario

    usuario = contas.atualizar_perfil("ana.lima@ufrpe.br", {"periodo": None})
    assert usuario.periodo is None and usuario.altura_cm == 172


@pytest.mark.parametrize(
    "campos",
    [
        {"esporte": "Quadribol"},
        {"periodo": 20},
        {"altura_cm": 50},
        {"nome": "A"},
        {"nome": None},
        {"funcao": "Técnico"},
        {"email": "outro@ufrpe.br"},
    ],
)
def test_atualizar_perfil_recusa_valores_invalidos(contas, campos):
    cadastrar(contas)
    with pytest.raises(ErroValidacao):
        contas.atualizar_perfil("ana.lima@ufrpe.br", campos)


def test_excluir_conta_exige_senha(contas):
    cadastrar(contas)
    with pytest.raises(ErroAutenticacao):
        contas.excluir_conta("ana.lima@ufrpe.br", "Errada#123")
    contas.excluir_conta("ana.lima@ufrpe.br", SENHA)
    assert contas.email_disponivel("ana.lima@ufrpe.br")
