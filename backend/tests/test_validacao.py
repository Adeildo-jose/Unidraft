from datetime import datetime

import pytest

from unidraft.erros import ErroValidacao
from unidraft.tempo import FUSO_LOCAL
from unidraft.validacao import (
    validar_data_hora,
    validar_email,
    validar_limite,
    validar_nome,
    validar_senha,
)


class TestEmail:
    @pytest.mark.parametrize(
        "email",
        [
            "joao.silva@ufrpe.br",
            "maria.souza2@ufrpe.br",
            "ana.maria.lima@ufrpe.br",
            "pedro@ufrpe.br",
        ],
    )
    def test_aceita_emails_institucionais(self, email):
        assert validar_email(email) == email

    def test_normaliza_maiusculas_e_espacos(self):
        assert validar_email("  Joao.Silva@UFRPE.br ") == "joao.silva@ufrpe.br"

    @pytest.mark.parametrize(
        "email",
        ["", "joao.silva@gmail.com", "joao..silva@ufrpe.br", "joao silva@ufrpe.br", "@ufrpe.br"],
    )
    def test_recusa_emails_invalidos(self, email):
        with pytest.raises(ErroValidacao):
            validar_email(email)


class TestNome:
    @pytest.mark.parametrize("nome", ["José da Silva", "Ana-Clara", "D'Ávila Souza"])
    def test_aceita_nomes_validos(self, nome):
        assert validar_nome(nome) == nome

    def test_remove_espacos_extras(self):
        assert validar_nome("  Maria   Souza ") == "Maria Souza"

    @pytest.mark.parametrize("nome", ["", "Jo", "João 2", "a" * 101, "Maria@"])
    def test_recusa_nomes_invalidos(self, nome):
        with pytest.raises(ErroValidacao):
            validar_nome(nome)


class TestSenha:
    def test_aceita_senha_forte(self):
        assert validar_senha("Forte#2027") == "Forte#2027"

    @pytest.mark.parametrize(
        ("senha", "trecho"),
        [
            ("", "vazia"),
            ("Ab1!", "8 caracteres"),
            ("semmaiuscula1!", "maiúscula"),
            ("SEMMINUSCULA1!", "minúscula"),
            ("SemNumero!!", "número"),
            ("SemEspecial12", "especial"),
            ("Aa1!" + "x" * 61, "no máximo"),
        ],
    )
    def test_recusa_senha_fraca_com_mensagem_clara(self, senha, trecho):
        with pytest.raises(ErroValidacao, match=trecho):
            validar_senha(senha)


class TestDataHora:
    agora = datetime(2027, 3, 1, 10, 0, tzinfo=FUSO_LOCAL)

    def test_converte_formato_brasileiro(self):
        data = validar_data_hora("15/03/2027 14:30", self.agora)
        assert data == datetime(2027, 3, 15, 14, 30, tzinfo=FUSO_LOCAL)
        assert data.utcoffset().total_seconds() == -3 * 3600

    @pytest.mark.parametrize("texto", ["15-03-2027 14:30", "31/02/2027 10:00", "amanhã", ""])
    def test_recusa_formato_invalido(self, texto):
        with pytest.raises(ErroValidacao, match="formato"):
            validar_data_hora(texto, self.agora)

    def test_recusa_data_no_passado(self):
        with pytest.raises(ErroValidacao, match="futuro"):
            validar_data_hora("28/02/2027 10:00", self.agora)


@pytest.mark.parametrize("limite", [0, -1, 501])
def test_limite_fora_do_intervalo(limite):
    with pytest.raises(ErroValidacao):
        validar_limite(limite)
