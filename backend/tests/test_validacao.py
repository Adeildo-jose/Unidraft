import pytest

from unidraft.erros import ErroValidacao
from unidraft.validacao import (
    validar_altura,
    validar_criterios,
    validar_email,
    validar_limite,
    validar_nome,
    validar_notas,
    validar_periodo,
    validar_senha,
    validar_texto,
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


class TestTexto:
    def test_remove_espacos_nas_pontas(self):
        assert validar_texto("  Ginásio  ", "O local", 3, 200) == "Ginásio"

    @pytest.mark.parametrize(
        ("valor", "trecho"), [("", "vazio"), ("ab", "mínimo 3"), ("x" * 201, "máximo 200")]
    )
    def test_recusa_fora_do_tamanho(self, valor, trecho):
        with pytest.raises(ErroValidacao, match=trecho):
            validar_texto(valor, "O local", 3, 200)


class TestCriterios:
    def test_limpa_espacos(self):
        assert validar_criterios([" Técnica ", "Tática"]) == ["Técnica", "Tática"]

    @pytest.mark.parametrize(
        ("criterios", "trecho"),
        [
            ([], "pelo menos um"),
            ([f"Critério {i}" for i in range(11)], "no máximo"),
            (["Técnica", "técnica"], "repetir"),
            (["X"], "mínimo"),
        ],
    )
    def test_recusa_criterios_invalidos(self, criterios, trecho):
        with pytest.raises(ErroValidacao, match=trecho):
            validar_criterios(criterios)


class TestNotas:
    criterios = ("Técnica", "Tática")

    def test_arredonda_e_segue_a_ordem_dos_criterios(self):
        notas = validar_notas({"Tática": 7, "Técnica": 8.456}, self.criterios)
        assert list(notas.items()) == [("Técnica", 8.46), ("Tática", 7.0)]

    @pytest.mark.parametrize(
        ("notas", "trecho"),
        [
            ({"Técnica": 8}, "Falta a nota de: Tática"),
            ({"Técnica": 8, "Tática": 7, "Força": 9}, "não existe"),
            ({"Técnica": 11, "Tática": 7}, "entre 0 e 10"),
            ({"Técnica": -1, "Tática": 7}, "entre 0 e 10"),
        ],
    )
    def test_recusa_notas_invalidas(self, notas, trecho):
        with pytest.raises(ErroValidacao, match=trecho):
            validar_notas(notas, self.criterios)


@pytest.mark.parametrize(
    ("funcao", "valor"),
    [(validar_periodo, 0), (validar_periodo, 15), (validar_altura, 99), (validar_altura, 251)],
)
def test_periodo_e_altura_fora_do_intervalo(funcao, valor):
    with pytest.raises(ErroValidacao):
        funcao(valor)


@pytest.mark.parametrize("limite", [0, -1, 501])
def test_limite_fora_do_intervalo(limite):
    with pytest.raises(ErroValidacao):
        validar_limite(limite)
