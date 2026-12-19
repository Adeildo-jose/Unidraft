"""Testes de ponta a ponta da API: requisições HTTP de verdade contra a aplicação."""

from __future__ import annotations

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from tests.conftest import AGORA, SENHA
from unidraft.api.app import criar_app
from unidraft.config import Config

DATA_FUTURA = (AGORA + timedelta(days=7)).isoformat()


@pytest.fixture
def cliente(engine, hasher, notificador, relogio, tmp_path) -> TestClient:
    config = Config(
        diretorio_dados=tmp_path, database_url="", jwt_segredo="segredo-de-teste-123456789012345"
    )
    app = criar_app(config, engine=engine, hasher=hasher, notificador=notificador, relogio=relogio)
    with TestClient(app) as cliente:
        yield cliente


@pytest.fixture
def cadastrar(cliente):
    def _cadastrar(
        email: str, funcao: str = "Atleta", esporte: str | None = "Futsal", **extra
    ) -> dict:
        dados = {
            "nome": "Fulano de Tal",
            "email": email,
            "senha": SENHA,
            "modalidade": "Masculino",
            "funcao": funcao,
        }
        resposta = cliente.post("/auth/cadastro", json=dados | extra)
        assert resposta.status_code == 201, resposta.text
        cabecalhos = {"Authorization": f"Bearer {login(cliente, email)}"}
        if esporte:
            assert (
                cliente.patch("/me", json={"esporte": esporte}, headers=cabecalhos).status_code
                == 200
            )
        return cabecalhos

    return _cadastrar


def login(cliente: TestClient, email: str, senha: str = SENHA) -> str:
    resposta = cliente.post("/auth/login", data={"username": email, "password": senha})
    assert resposta.status_code == 200, resposta.text
    return resposta.json()["access_token"]


@pytest.fixture
def tecnico(cadastrar) -> dict:
    return cadastrar("joao.tecnico@ufrpe.br", funcao="Técnico", nome="João Técnico")


@pytest.fixture
def atleta(cadastrar) -> dict:
    return cadastrar("maria.atleta@ufrpe.br")


@pytest.fixture
def seletiva(cliente, tecnico) -> dict:
    resposta = cliente.post(
        "/seletivas",
        json={"data_hora": DATA_FUTURA, "limite": 2, "modalidade": "Misto"},
        headers=tecnico,
    )
    assert resposta.status_code == 201, resposta.text
    return resposta.json()


# ------------------------------------------------------------ autenticação


def test_cadastro_e_login(cliente):
    resposta = cliente.post(
        "/auth/cadastro",
        json={
            "nome": "Ana Lima",
            "email": "Ana.Lima@ufrpe.br",
            "senha": SENHA,
            "modalidade": "Feminino",
            "funcao": "Atleta",
        },
    )
    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["email"] == "ana.lima@ufrpe.br"
    assert "senha" not in corpo and "senha_hash" not in corpo

    login_resposta = cliente.post(
        "/auth/login", data={"username": "ana.lima@ufrpe.br", "password": SENHA}
    )
    assert login_resposta.json()["token_type"] == "bearer"
    assert login_resposta.json()["usuario"]["nome"] == "Ana Lima"


def test_cadastro_duplicado_retorna_409(cliente, atleta):
    dados = {
        "nome": "Outra",
        "email": "MARIA.atleta@ufrpe.br",
        "senha": SENHA,
        "modalidade": "Feminino",
        "funcao": "Atleta",
    }
    resposta = cliente.post("/auth/cadastro", json=dados)
    assert resposta.status_code == 409
    assert resposta.json() == {"detail": "Este e-mail já está cadastrado."}


def test_cadastro_invalido_retorna_422_com_mensagem(cliente):
    dados = {
        "nome": "Ana",
        "email": "ana@gmail.com",
        "senha": SENHA,
        "modalidade": "Feminino",
        "funcao": "Atleta",
    }
    resposta = cliente.post("/auth/cadastro", json=dados)
    assert resposta.status_code == 422
    assert "institucional" in resposta.json()["detail"]


def test_cadastro_nao_aceita_campos_extras(cliente):
    dados = {
        "nome": "Ana Lima",
        "email": "ana@ufrpe.br",
        "senha": SENHA,
        "modalidade": "Feminino",
        "funcao": "Atleta",
        "admin": True,
    }
    assert cliente.post("/auth/cadastro", json=dados).status_code == 422


def test_login_errado_retorna_401(cliente, atleta):
    resposta = cliente.post(
        "/auth/login", data={"username": "maria.atleta@ufrpe.br", "password": "Errada@123"}
    )
    assert resposta.status_code == 401
    assert resposta.headers["WWW-Authenticate"] == "Bearer"


def test_rotas_protegidas_exigem_token(cliente):
    assert cliente.get("/me").status_code == 401
    assert cliente.get("/me", headers={"Authorization": "Bearer token-falso"}).status_code == 401


def test_token_expira(cliente, atleta, relogio):
    assert cliente.get("/me", headers=atleta).status_code == 200
    relogio.avancar(minutes=61)
    assert cliente.get("/me", headers=atleta).status_code == 401


# -------------------------------------------------------------------- conta


def test_perfil_e_atualizacao(cliente, atleta):
    resposta = cliente.patch(
        "/me", json={"nome": "Maria Clara", "modalidade": "Feminino"}, headers=atleta
    )
    assert resposta.status_code == 200
    perfil = cliente.get("/me", headers=atleta).json()
    assert (perfil["nome"], perfil["modalidade"], perfil["esporte"]) == (
        "Maria Clara",
        "Feminino",
        "Futsal",
    )


def test_atualizacao_invalida_nao_grava_nada(cliente, atleta):
    resposta = cliente.patch(
        "/me", json={"nome": "Maria Clara", "esporte": "Quadribol"}, headers=atleta
    )
    assert resposta.status_code == 422
    # O nome era válido, mas a transação inteira foi desfeita.
    assert cliente.get("/me", headers=atleta).json()["nome"] == "Fulano de Tal"


def test_nao_da_para_trocar_a_propria_funcao(cliente, atleta):
    assert cliente.patch("/me", json={"funcao": "Técnico"}, headers=atleta).status_code == 422


def test_alterar_senha(cliente, atleta):
    resposta = cliente.put(
        "/me/senha", json={"senha_atual": SENHA, "nova_senha": "NovaSenha#1"}, headers=atleta
    )
    assert resposta.status_code == 204
    login(cliente, "maria.atleta@ufrpe.br", "NovaSenha#1")


def test_excluir_conta_invalida_o_token(cliente, atleta):
    assert (
        cliente.post("/me/exclusao", json={"senha": "Errada@123"}, headers=atleta).status_code
        == 401
    )
    assert cliente.post("/me/exclusao", json={"senha": SENHA}, headers=atleta).status_code == 204
    assert cliente.get("/me", headers=atleta).status_code == 401


# --------------------------------------------------------------- seletivas


def test_tecnico_cria_seletiva(seletiva):
    assert seletiva["esporte"] == "Futsal"
    assert seletiva["tecnico"] == "João Técnico"
    assert (seletiva["inscritos"], seletiva["vagas_restantes"], seletiva["situacao"]) == (
        0,
        2,
        "aberta",
    )


def test_data_sem_fuso_e_horario_de_recife(cliente, tecnico):
    resposta = cliente.post(
        "/seletivas",
        json={"data_hora": "2027-03-15T14:00:00", "limite": 5, "modalidade": "Misto"},
        headers=tecnico,
    )
    assert resposta.json()["data_hora"] == "2027-03-15T17:00:00Z"


def test_atleta_nao_cria_seletiva(cliente, atleta):
    resposta = cliente.post(
        "/seletivas",
        json={"data_hora": DATA_FUTURA, "limite": 5, "modalidade": "Misto"},
        headers=atleta,
    )
    assert resposta.status_code == 403


def test_vitrine_publica_com_filtros(cliente, seletiva):
    assert [s["id"] for s in cliente.get("/seletivas").json()] == [seletiva["id"]]
    assert cliente.get("/seletivas", params={"esporte": "Vôlei"}).json() == []
    assert cliente.get("/seletivas", params={"modalidade": "Feminino"}).json() == []
    assert cliente.get(f"/seletivas/{seletiva['id']}").json()["id"] == seletiva["id"]
    assert cliente.get("/seletivas/9999").status_code == 404


def test_fluxo_completo_de_inscricao(cliente, seletiva, atleta, tecnico, cadastrar, notificador):
    id_seletiva = seletiva["id"]

    disponiveis = cliente.get("/me/seletivas-disponiveis", headers=atleta).json()
    assert [(s["id"], s["inscrito"]) for s in disponiveis] == [(id_seletiva, False)]

    resposta = cliente.post(f"/seletivas/{id_seletiva}/inscricao", headers=atleta)
    assert resposta.status_code == 201
    assert (resposta.json()["inscrito"], resposta.json()["vagas_restantes"]) == (True, 1)
    # O e-mail é enviado em segundo plano, depois da resposta.
    assert notificador.enviados[-1].destinatarios == ["joao.tecnico@ufrpe.br"]

    assert cliente.post(f"/seletivas/{id_seletiva}/inscricao", headers=atleta).status_code == 409
    assert [s["id"] for s in cliente.get("/me/inscricoes", headers=atleta).json()] == [id_seletiva]

    inscritos = cliente.get(f"/seletivas/{id_seletiva}/inscritos", headers=tecnico).json()
    assert inscritos == [
        {"nome": "Fulano de Tal", "email": "maria.atleta@ufrpe.br", "modalidade": "Masculino"}
    ]

    # Lota a seletiva (limite 2) e confere que um terceiro atleta é recusado.
    cliente.post(f"/seletivas/{id_seletiva}/inscricao", headers=cadastrar("segundo@ufrpe.br"))
    resposta = cliente.post(
        f"/seletivas/{id_seletiva}/inscricao", headers=cadastrar("terceiro@ufrpe.br")
    )
    assert (resposta.status_code, resposta.json()["detail"]) == (409, "Esta seletiva está lotada.")
    assert cliente.get(f"/seletivas/{id_seletiva}").json()["situacao"] == "lotada"

    resposta = cliente.delete(f"/seletivas/{id_seletiva}/inscricao", headers=atleta)
    assert (resposta.status_code, resposta.json()["inscrito"]) == (200, False)
    assert cliente.get("/me/inscricoes", headers=atleta).json() == []


def test_so_o_dono_ve_inscritos_e_cancela(cliente, seletiva, cadastrar, atleta):
    outro = cadastrar("outro.tecnico@ufrpe.br", funcao="Técnico")
    id_seletiva = seletiva["id"]
    assert cliente.get(f"/seletivas/{id_seletiva}/inscritos", headers=outro).status_code == 403
    assert cliente.get(f"/seletivas/{id_seletiva}/inscritos", headers=atleta).status_code == 403
    assert cliente.post(f"/seletivas/{id_seletiva}/cancelamento", headers=outro).status_code == 403


def test_cancelar_seletiva_avisa_inscritos(cliente, seletiva, tecnico, atleta, notificador):
    cliente.post(f"/seletivas/{seletiva['id']}/inscricao", headers=atleta)

    resposta = cliente.post(f"/seletivas/{seletiva['id']}/cancelamento", headers=tecnico)

    assert resposta.json()["situacao"] == "cancelada"
    assert notificador.enviados[-1].destinatarios == ["maria.atleta@ufrpe.br"]
    assert cliente.get("/seletivas").json() == []
    assert [s["situacao"] for s in cliente.get("/me/seletivas", headers=tecnico).json()] == [
        "cancelada"
    ]
    assert (
        cliente.post(f"/seletivas/{seletiva['id']}/cancelamento", headers=tecnico).status_code
        == 409
    )


def test_seletiva_encerrada_sai_da_vitrine(cliente, seletiva, tecnico, relogio):
    relogio.avancar(days=8)
    assert cliente.get("/seletivas").json() == []
    assert cliente.get(f"/seletivas/{seletiva['id']}").json()["situacao"] == "encerrada"


def test_rotas_de_papel_errado(cliente, atleta, tecnico):
    assert cliente.get("/me/seletivas", headers=atleta).status_code == 403
    assert (
        cliente.get("/me/seletivas-disponiveis", headers=cadastrar_sem_esporte(cliente)).status_code
        == 409
    )


def cadastrar_sem_esporte(cliente) -> dict:
    dados = {
        "nome": "Sem Esporte",
        "email": "sem.esporte@ufrpe.br",
        "senha": SENHA,
        "modalidade": "Masculino",
        "funcao": "Atleta",
    }
    cliente.post("/auth/cadastro", json=dados)
    return {"Authorization": f"Bearer {login(cliente, 'sem.esporte@ufrpe.br')}"}


# ------------------------------------------------------------------- geral


def test_esportes_e_saude(cliente):
    esportes = cliente.get("/esportes").json()
    assert "Futsal" in esportes["coletivos"] and "Judô" in esportes["individuais"]
    assert cliente.get("/saude").json() == {"status": "ok"}


def test_documentacao_openapi(cliente):
    assert cliente.get("/docs").status_code == 200
    assert "/seletivas/{id_seletiva}/inscricao" in cliente.get("/openapi.json").json()["paths"]


def test_cors_libera_o_frontend(cliente):
    resposta = cliente.options(
        "/seletivas",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert resposta.headers["access-control-allow-origin"] == "http://localhost:5173"
