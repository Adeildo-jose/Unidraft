"""Testes de ponta a ponta da API: requisições HTTP de verdade contra a aplicação."""

from __future__ import annotations

import csv
import io
from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from tests.conftest import AGORA, SEGREDO, SENHA
from unidraft.api.app import criar_app
from unidraft.aplicacao import montar_servicos
from unidraft.config import Config
from unidraft.notificacoes import NotificadorNulo
from unidraft.tokens import GerenciadorTokens

DATA_FUTURA = (AGORA + timedelta(days=7)).isoformat()
CRITERIOS = ["Técnica", "Tática"]


def criar_cliente(engine, hasher, notificador, relogio, tmp_path, **config) -> TestClient:
    config = Config(diretorio_dados=tmp_path, database_url="", jwt_segredo=SEGREDO, **config)
    app = criar_app(config, engine=engine, hasher=hasher, notificador=notificador, relogio=relogio)
    return TestClient(app)


@pytest.fixture
def cliente(engine, hasher, notificador, relogio, tmp_path) -> TestClient:
    with criar_cliente(engine, hasher, notificador, relogio, tmp_path) as cliente:
        yield cliente


def login(cliente: TestClient, email: str, senha: str = SENHA) -> dict:
    resposta = cliente.post("/auth/login", data={"username": email, "password": senha})
    assert resposta.status_code == 200, resposta.text
    return {"Authorization": f"Bearer {resposta.json()['access_token']}"}


@pytest.fixture
def coordenacao(cliente, fabrica_sessoes, hasher, relogio) -> dict:
    """Conta da coordenação, criada como o comando de administração faz."""
    with fabrica_sessoes() as sessao, sessao.begin():
        servicos = montar_servicos(
            sessao, NotificadorNulo(), hasher, GerenciadorTokens(SEGREDO, relogio), relogio=relogio
        )
        servicos.contas.criar_coordenacao("Carla Coordenadora", "carla.coord@ufrpe.br", SENHA)
    return login(cliente, "carla.coord@ufrpe.br")


@pytest.fixture
def cadastrar(cliente, coordenacao):
    def _cadastrar(
        email: str,
        funcao: str = "Atleta",
        esporte: str | None = "Futsal",
        aprovar: bool = True,
        **extra,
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
        if funcao == "Técnico" and aprovar:
            id_tecnico = resposta.json()["id"]
            aprovacao = cliente.post(
                f"/coordenacao/tecnicos/{id_tecnico}/aprovacao", headers=coordenacao
            )
            assert aprovacao.status_code == 200, aprovacao.text
        cabecalhos = login(cliente, email)
        if esporte:
            resposta = cliente.patch("/me", json={"esporte": esporte}, headers=cabecalhos)
            assert resposta.status_code == 200, resposta.text
        return cabecalhos

    return _cadastrar


@pytest.fixture
def tecnico(cadastrar) -> dict:
    return cadastrar("joao.tecnico@ufrpe.br", funcao="Técnico", nome="João Técnico")


@pytest.fixture
def atleta(cadastrar) -> dict:
    return cadastrar("maria.atleta@ufrpe.br", nome="Maria Atleta")


@pytest.fixture
def criar_seletiva(cliente, tecnico):
    def _criar(**campos) -> dict:
        dados = {
            "titulo": "Seletiva de Futsal 2027.1",
            "local": "Ginásio do DEFIS",
            "data_hora": DATA_FUTURA,
            "limite": 2,
            "modalidade": "Misto",
            "criterios": CRITERIOS,
        }
        resposta = cliente.post("/seletivas", json=dados | campos, headers=tecnico)
        assert resposta.status_code == 201, resposta.text
        return resposta.json()

    return _criar


@pytest.fixture
def seletiva(criar_seletiva) -> dict:
    return criar_seletiva()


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
    usuario = resposta.json()
    assert usuario["email"] == "ana.lima@ufrpe.br"
    assert (usuario["status"], usuario["email_confirmado"]) == ("ativa", True)
    assert "senha" not in str(usuario).lower()

    resposta = cliente.post(
        "/auth/login", data={"username": "ana.lima@ufrpe.br", "password": SENHA}
    )
    corpo = resposta.json()
    assert corpo["token_type"] == "bearer"
    assert corpo["expira_em_segundos"] == 3600
    assert corpo["usuario"]["nome"] == "Ana Lima"


def test_cadastro_duplicado_retorna_409(cliente, atleta):
    resposta = cliente.post(
        "/auth/cadastro",
        json={
            "nome": "Outra Maria",
            "email": "maria.atleta@ufrpe.br",
            "senha": SENHA,
            "modalidade": "Feminino",
            "funcao": "Atleta",
        },
    )
    assert resposta.status_code == 409
    assert resposta.json() == {"detail": "Este e-mail já está cadastrado."}


def test_cadastro_invalido_retorna_422_com_mensagem(cliente):
    dados = {
        "nome": "Ana Lima",
        "email": "ana@gmail.com",
        "senha": SENHA,
        "modalidade": "Feminino",
        "funcao": "Atleta",
    }
    resposta = cliente.post("/auth/cadastro", json=dados)
    assert resposta.status_code == 422
    assert "ufrpe.br" in resposta.json()["detail"]

    resposta = cliente.post("/auth/cadastro", json=dados | {"funcao": "Coordenação"})
    assert resposta.status_code == 422  # ninguém se cadastra como coordenação


def test_cadastro_nao_aceita_campos_extras(cliente):
    resposta = cliente.post(
        "/auth/cadastro",
        json={
            "nome": "Ana Lima",
            "email": "ana@ufrpe.br",
            "senha": SENHA,
            "modalidade": "Feminino",
            "funcao": "Atleta",
            "status": "ativa",
        },
    )
    assert resposta.status_code == 422


def test_login_errado_retorna_401(cliente, atleta):
    resposta = cliente.post(
        "/auth/login", data={"username": "maria.atleta@ufrpe.br", "password": "Errada#123"}
    )
    assert resposta.status_code == 401
    assert resposta.headers["www-authenticate"] == "Bearer"


def test_rotas_protegidas_exigem_token(cliente):
    assert cliente.get("/me").status_code == 401
    assert cliente.get("/me", headers={"Authorization": "Bearer lixo"}).status_code == 401


def test_token_expira(cliente, atleta, relogio):
    relogio.avancar(minutes=61)
    assert cliente.get("/me", headers=atleta).status_code == 401


def test_confirmacao_de_email_obrigatoria(engine, hasher, notificador, relogio, tmp_path):
    with criar_cliente(
        engine, hasher, notificador, relogio, tmp_path, exigir_confirmacao_email=True
    ) as cliente:
        dados = {
            "nome": "Ana Lima",
            "email": "ana@ufrpe.br",
            "senha": SENHA,
            "modalidade": "Feminino",
            "funcao": "Atleta",
        }
        assert cliente.post("/auth/cadastro", json=dados).json()["email_confirmado"] is False
        login_antes = cliente.post(
            "/auth/login", data={"username": "ana@ufrpe.br", "password": SENHA}
        )
        assert login_antes.status_code == 403

        assert (
            cliente.post("/auth/reenviar-confirmacao", json={"email": "ana@ufrpe.br"}).status_code
            == 202
        )
        token = notificador.ultimo_link("ana@ufrpe.br")
        assert cliente.post("/auth/confirmar-email", json={"token": "x.y.z"}).status_code == 401
        resposta = cliente.post("/auth/confirmar-email", json={"token": token})
        assert resposta.json()["email_confirmado"] is True
        login(cliente, "ana@ufrpe.br")


def test_recuperar_senha(cliente, atleta, notificador):
    resposta = cliente.post("/auth/recuperar-senha", json={"email": "maria.atleta@ufrpe.br"})
    assert resposta.status_code == 202
    assert (
        cliente.post("/auth/recuperar-senha", json={"email": "ninguem@ufrpe.br"}).status_code == 202
    )

    token = notificador.ultimo_link("maria.atleta@ufrpe.br")
    nova = {"token": token, "nova_senha": "Outra#2027"}
    assert cliente.post("/auth/redefinir-senha", json=nova).status_code == 204
    assert cliente.post("/auth/redefinir-senha", json=nova).status_code == 401  # uma vez só

    assert cliente.get("/me", headers=atleta).status_code == 401  # sessão antiga encerrada
    login(cliente, "maria.atleta@ufrpe.br", "Outra#2027")


# ------------------------------------------------------------------- conta


def test_perfil_completo(cliente, atleta):
    resposta = cliente.patch(
        "/me",
        json={"curso": "Educação Física", "periodo": 3, "posicao": "Ala", "altura_cm": 178},
        headers=atleta,
    )
    assert resposta.status_code == 200
    perfil = cliente.get("/me", headers=atleta).json()
    assert (perfil["curso"], perfil["periodo"], perfil["posicao"], perfil["altura_cm"]) == (
        "Educação Física",
        3,
        "Ala",
        178,
    )
    assert perfil["esporte"] == "Futsal"  # não enviado: continua igual

    perfil = cliente.patch("/me", json={"periodo": None}, headers=atleta).json()
    assert perfil["periodo"] is None and perfil["altura_cm"] == 178


def test_atualizacao_invalida_nao_grava_nada(cliente, atleta):
    resposta = cliente.patch(
        "/me", json={"nome": "Nome Novo", "esporte": "Quadribol"}, headers=atleta
    )
    assert resposta.status_code == 422
    assert cliente.get("/me", headers=atleta).json()["nome"] == "Maria Atleta"


def test_nao_da_para_trocar_a_propria_funcao_ou_status(cliente, atleta):
    assert cliente.patch("/me", json={"funcao": "Técnico"}, headers=atleta).status_code == 422
    assert cliente.patch("/me", json={"status": "ativa"}, headers=atleta).status_code == 422


def test_alterar_senha(cliente, atleta):
    dados = {"senha_atual": SENHA, "nova_senha": "Outra#2027"}
    assert cliente.put("/me/senha", json=dados, headers=atleta).status_code == 204
    assert cliente.get("/me", headers=atleta).status_code == 401  # sessões antigas encerradas
    login(cliente, "maria.atleta@ufrpe.br", "Outra#2027")


def test_excluir_conta_invalida_o_token(cliente, atleta):
    assert (
        cliente.post("/me/exclusao", json={"senha": "Errada#123"}, headers=atleta).status_code
        == 401
    )
    assert cliente.post("/me/exclusao", json={"senha": SENHA}, headers=atleta).status_code == 204
    assert cliente.get("/me", headers=atleta).status_code == 401


# ------------------------------------------------------- coordenação e técnicos


def test_tecnico_pendente_ate_a_coordenacao_aprovar(cliente, cadastrar, coordenacao, notificador):
    pendente = cadastrar("pedro.tecnico@ufrpe.br", funcao="Técnico", aprovar=False)
    dados = {
        "titulo": "Seletiva",
        "local": "Ginásio",
        "data_hora": DATA_FUTURA,
        "limite": 5,
        "modalidade": "Misto",
    }
    resposta = cliente.post("/seletivas", json=dados, headers=pendente)
    assert resposta.status_code == 403
    assert "aguarda aprovação" in resposta.json()["detail"]

    pendentes = cliente.get("/coordenacao/tecnicos?status=pendente", headers=coordenacao).json()
    assert [t["email"] for t in pendentes] == ["pedro.tecnico@ufrpe.br"]

    resposta = cliente.post(
        f"/coordenacao/tecnicos/{pendentes[0]['id']}/aprovacao", headers=coordenacao
    )
    assert resposta.json()["status"] == "ativa"
    assert notificador.para("pedro.tecnico@ufrpe.br")
    assert cliente.post("/seletivas", json=dados, headers=pendente).status_code == 201


def test_recusar_tecnico(cliente, cadastrar, coordenacao):
    cadastrar("pedro.tecnico@ufrpe.br", funcao="Técnico", aprovar=False)
    [pendente] = cliente.get("/coordenacao/tecnicos?status=pendente", headers=coordenacao).json()
    caminho = f"/coordenacao/tecnicos/{pendente['id']}/recusa"
    assert cliente.post(caminho, headers=coordenacao).json()["status"] == "recusada"
    assert cliente.post(caminho, headers=coordenacao).status_code == 409


def test_rotas_da_coordenacao_sao_restritas(cliente, atleta, tecnico):
    for cabecalhos in (atleta, tecnico):
        assert cliente.get("/coordenacao/painel", headers=cabecalhos).status_code == 403
        assert cliente.get("/coordenacao/tecnicos", headers=cabecalhos).status_code == 403


def test_painel(cliente, coordenacao, seletiva, atleta):
    cliente.post(f"/seletivas/{seletiva['id']}/inscricao", headers=atleta)
    painel = cliente.get("/coordenacao/painel", headers=coordenacao).json()

    assert (painel["atletas"], painel["tecnicos_ativos"]) == (1, 1)
    assert painel["seletivas"] == {"aberta": 1, "cancelada": 0, "finalizada": 0}
    assert painel["inscricoes_confirmadas"] == 1
    assert painel["por_esporte"] == [{"esporte": "Futsal", "seletivas": 1, "inscricoes": 1}]
    assert painel["taxa_aprovacao"] is None


# --------------------------------------------------------------- seletivas


def test_tecnico_cria_seletiva(seletiva):
    assert seletiva["esporte"] == "Futsal"
    assert seletiva["tecnico"] == "João Técnico"
    assert seletiva["criterios"] == CRITERIOS
    assert (seletiva["situacao"], seletiva["vagas_restantes"]) == ("aberta", 2)
    assert seletiva["data_hora"] == "2027-03-08T13:00:00Z"
    assert seletiva["prazo_inscricao"] == seletiva["data_hora"]


def test_data_sem_fuso_e_horario_de_recife(criar_seletiva):
    seletiva = criar_seletiva(data_hora="2027-05-01T09:00:00")
    assert seletiva["data_hora"] == "2027-05-01T12:00:00Z"


def test_criar_com_dados_invalidos(cliente, tecnico):
    dados = {"titulo": "Seletiva", "local": "Ginásio", "limite": 5, "modalidade": "Misto"}
    passado = cliente.post(
        "/seletivas",
        json=dados | {"data_hora": (AGORA - timedelta(days=1)).isoformat()},
        headers=tecnico,
    )
    assert passado.status_code == 422 and "futuro" in passado.json()["detail"]
    sem_data = cliente.post("/seletivas", json=dados, headers=tecnico)
    assert sem_data.status_code == 422


def test_atleta_nao_cria_seletiva(cliente, atleta):
    dados = {
        "titulo": "Seletiva",
        "local": "Ginásio",
        "data_hora": DATA_FUTURA,
        "limite": 5,
        "modalidade": "Misto",
    }
    assert cliente.post("/seletivas", json=dados, headers=atleta).status_code == 403


def test_vitrine_publica_com_filtros(cliente, criar_seletiva):
    futsal = criar_seletiva(titulo="Peneira do futsal")
    criar_seletiva(modalidade="Feminino", data_hora=(AGORA + timedelta(days=20)).isoformat())

    assert len(cliente.get("/seletivas").json()) == 2
    assert [s["id"] for s in cliente.get("/seletivas?busca=peneira").json()] == [futsal["id"]]
    assert len(cliente.get("/seletivas?modalidade=Feminino").json()) == 1
    assert cliente.get("/seletivas?esporte=Vôlei").json() == []
    ate = (AGORA + timedelta(days=10)).isoformat()
    assert [s["id"] for s in cliente.get("/seletivas", params={"ate": ate}).json()] == [
        futsal["id"]
    ]
    assert cliente.get(f"/seletivas/{futsal['id']}").json()["titulo"] == "Peneira do futsal"
    assert cliente.get("/seletivas/9999").status_code == 404


def test_editar_seletiva(cliente, seletiva, tecnico, cadastrar):
    caminho = f"/seletivas/{seletiva['id']}"
    editada = cliente.patch(
        caminho, json={"local": "Quadra 2", "limite": 5}, headers=tecnico
    ).json()
    assert (editada["local"], editada["limite"], editada["titulo"]) == (
        "Quadra 2",
        5,
        seletiva["titulo"],
    )
    outro = cadastrar("outro.tecnico@ufrpe.br", funcao="Técnico")
    assert cliente.patch(caminho, json={"local": "Outro"}, headers=outro).status_code == 403


def test_fluxo_de_inscricao_com_lista_de_espera(cliente, seletiva, cadastrar, notificador):
    atletas = [cadastrar(f"atleta{i}@ufrpe.br") for i in range(1, 4)]
    caminho = f"/seletivas/{seletiva['id']}/inscricao"

    respostas = [cliente.post(caminho, headers=a) for a in atletas]
    assert [r.status_code for r in respostas] == [201, 201, 201]
    terceira = respostas[2].json()
    assert terceira["situacao"] == "lotada"
    assert terceira["minha_inscricao"]["status"] == "lista_espera"
    assert terceira["minha_inscricao"]["posicao_espera"] == 1
    assert cliente.post(caminho, headers=atletas[2]).status_code == 409

    # A primeira desiste: a terceira assume a vaga.
    assert cliente.delete(caminho, headers=atletas[0]).status_code == 200
    minhas = cliente.get("/me/inscricoes", headers=atletas[2]).json()
    assert minhas[0]["minha_inscricao"] == {
        "id": terceira["minha_inscricao"]["id"],
        "status": "confirmada",
        "posicao_espera": None,
        "resultado": None,
        "notas": None,
        "media": None,
        "observacao": None,
    }
    assert notificador.para("atleta3@ufrpe.br")
    assert cliente.get("/me/inscricoes", headers=atletas[0]).json() == []


def test_seletivas_disponiveis_para_o_atleta(cliente, seletiva, atleta, cadastrar):
    disponiveis = cliente.get("/me/seletivas-disponiveis", headers=atleta).json()
    assert [s["id"] for s in disponiveis] == [seletiva["id"]]
    assert disponiveis[0]["minha_inscricao"] is None

    sem_esporte = cadastrar("sem.esporte@ufrpe.br", esporte=None)
    assert cliente.get("/me/seletivas-disponiveis", headers=sem_esporte).status_code == 409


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


def test_rotas_de_papel_errado(cliente, seletiva, atleta, tecnico):
    assert cliente.get("/me/seletivas", headers=atleta).status_code == 403
    assert (
        cliente.post(f"/seletivas/{seletiva['id']}/inscricao", headers=tecnico).status_code == 403
    )
    for caminho in ("inscricoes", "inscricoes.csv", "ranking"):
        assert (
            cliente.get(f"/seletivas/{seletiva['id']}/{caminho}", headers=atleta).status_code == 403
        )


# ------------------------------------------------------- avaliação e resultado


@pytest.fixture
def seletiva_com_inscritos(cliente, seletiva, cadastrar, relogio, tecnico) -> dict:
    """Dois confirmados (Ana e Bia), um na espera (Cris), e o horário já chegou."""
    for nome in ("Ana", "Bia", "Cris"):
        atleta = cadastrar(f"{nome.lower()}@ufrpe.br", nome=f"{nome} Souza")
        cliente.patch("/me", json={"curso": "Agronomia", "periodo": 2}, headers=atleta)
        cliente.post(f"/seletivas/{seletiva['id']}/inscricao", headers=atleta)
    relogio.avancar(days=7, hours=2)
    tecnico.update(login(cliente, "joao.tecnico@ufrpe.br"))  # o token antigo expirou
    return seletiva


def test_inscricoes_vistas_pelo_tecnico(cliente, seletiva_com_inscritos, tecnico):
    inscricoes = cliente.get(
        f"/seletivas/{seletiva_com_inscritos['id']}/inscricoes", headers=tecnico
    ).json()

    assert [i["atleta"]["nome"] for i in inscricoes] == ["Ana Souza", "Bia Souza", "Cris Souza"]
    assert [i["status"] for i in inscricoes] == ["confirmada", "confirmada", "lista_espera"]
    assert inscricoes[0]["atleta"]["curso"] == "Agronomia"
    assert inscricoes[2]["posicao_espera"] == 1


def test_avaliar_ranquear_e_publicar(
    cliente, seletiva_com_inscritos, tecnico, cadastrar, notificador
):
    id_seletiva = seletiva_com_inscritos["id"]
    inscricoes = cliente.get(f"/seletivas/{id_seletiva}/inscricoes", headers=tecnico).json()
    ana, bia, cris = (i["id"] for i in inscricoes)

    def avaliar(id_inscricao, **dados):
        return cliente.put(
            f"/seletivas/{id_seletiva}/inscricoes/{id_inscricao}/avaliacao",
            json=dados,
            headers=tecnico,
        )

    resposta = avaliar(ana, resultado="suplente", notas={"Técnica": 7, "Tática": 6})
    assert resposta.status_code == 200
    assert resposta.json()["media"] == 6.5
    assert avaliar(cris, resultado="ausente").status_code == 409  # está na espera
    assert avaliar(bia, resultado="aprovado", notas={"Técnica": 9}).status_code == 422
    assert cliente.post(f"/seletivas/{id_seletiva}/resultado", headers=tecnico).status_code == 409

    avaliar(bia, resultado="aprovado", notas={"Técnica": 9, "Tática": 9.5}, observacao="Craque")

    ranking = cliente.get(f"/seletivas/{id_seletiva}/ranking", headers=tecnico).json()
    assert [(r["posicao"], r["nome"], r["media"]) for r in ranking] == [
        (1, "Bia Souza", 9.25),
        (2, "Ana Souza", 6.5),
    ]

    # Antes da publicação, o atleta ainda não vê o resultado.
    bia_cabecalhos = login(cliente, "bia@ufrpe.br")
    minha = cliente.get("/me/inscricoes", headers=bia_cabecalhos).json()[0]["minha_inscricao"]
    assert minha["resultado"] is None and minha["notas"] is None

    publicada = cliente.post(f"/seletivas/{id_seletiva}/resultado", headers=tecnico).json()
    assert publicada["situacao"] == "finalizada"

    minha = cliente.get("/me/inscricoes", headers=bia_cabecalhos).json()[0]["minha_inscricao"]
    assert minha["resultado"] == "aprovado"
    assert minha["notas"] == {"Técnica": 9, "Tática": 9.5}
    assert (minha["media"], minha["observacao"]) == (9.25, "Craque")
    assert "Aprovado(a)" in notificador.para("bia@ufrpe.br")[-1].corpo

    assert (
        avaliar(ana, resultado="aprovado", notas={"Técnica": 10, "Tática": 10}).status_code == 409
    )


def test_exportar_csv(cliente, seletiva_com_inscritos, tecnico):
    id_seletiva = seletiva_com_inscritos["id"]
    [ana, *_] = cliente.get(f"/seletivas/{id_seletiva}/inscricoes", headers=tecnico).json()
    cliente.put(
        f"/seletivas/{id_seletiva}/inscricoes/{ana['id']}/avaliacao",
        json={"resultado": "aprovado", "notas": {"Técnica": 8.5, "Tática": 7}},
        headers=tecnico,
    )

    resposta = cliente.get(f"/seletivas/{id_seletiva}/inscricoes.csv", headers=tecnico)

    assert resposta.status_code == 200
    assert resposta.headers["content-type"].startswith("text/csv")
    assert f'filename="seletiva-{id_seletiva}.csv"' in resposta.headers["content-disposition"]
    assert resposta.content.startswith("\ufeff".encode())  # BOM: o Excel lê os acentos
    linhas = list(csv.reader(io.StringIO(resposta.text.lstrip("\ufeff")), delimiter=";"))
    cabecalho, primeira, *resto = linhas
    assert cabecalho[:3] == ["Situação", "Posição na espera", "Nome"]
    assert "Técnica" in cabecalho and "Tática" in cabecalho
    linha = dict(zip(cabecalho, primeira, strict=True))
    assert (linha["Nome"], linha["Situação"], linha["Curso"]) == (
        "Ana Souza",
        "Confirmada",
        "Agronomia",
    )
    assert (linha["Resultado"], linha["Média"], linha["Técnica"]) == ("aprovado", "7,75", "8,5")
    assert resto[-1][:2] == ["Lista de espera", "1"]


# ------------------------------------------------------------------- geral


def test_esportes_e_saude(cliente):
    esportes = cliente.get("/esportes").json()
    assert "Futsal" in esportes["coletivos"] and "Judô" in esportes["individuais"]
    assert cliente.get("/saude").json() == {"status": "ok"}


def test_documentacao_openapi(cliente):
    assert cliente.get("/docs").status_code == 200
    caminhos = cliente.get("/openapi.json").json()["paths"]
    assert "/seletivas/{id_seletiva}/inscricoes/{id_inscricao}/avaliacao" in caminhos
    assert "/coordenacao/painel" in caminhos


def test_cors_libera_o_frontend(cliente):
    resposta = cliente.options(
        "/seletivas",
        headers={"Origin": "http://localhost:5173", "Access-Control-Request-Method": "GET"},
    )
    assert resposta.headers["access-control-allow-origin"] == "http://localhost:5173"
