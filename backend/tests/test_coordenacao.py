"""Coordenação: aprovação de técnicos e painel de indicadores."""

from datetime import timedelta

import pytest

from tests.conftest import AGORA, dados_seletiva
from unidraft.erros import ErroNaoEncontrado, ErroPermissao, ErroRegraNegocio
from unidraft.modelos import Funcao, Resultado, StatusConta, StatusSeletiva


@pytest.fixture
def pendente(criar_usuario):
    return criar_usuario("pedro.tecnico@ufrpe.br", funcao=Funcao.TECNICO, aprovado=False)


def test_listar_tecnicos_por_status(coordenacao, coordenador, pendente, tecnico):
    def emails(status=None):
        return [t.email for t in coordenacao.listar_tecnicos(coordenador.email, status)]

    assert sorted(emails()) == sorted([pendente.email, tecnico.email])
    assert emails(StatusConta.PENDENTE) == [pendente.email]


def test_aprovar_tecnico_libera_criar_seletivas(
    coordenacao, coordenador, pendente, seletivas, notificador
):
    aprovado = coordenacao.aprovar_tecnico(coordenador.email, pendente.id)

    assert aprovado.status is StatusConta.ATIVA
    assert "aprovad" in notificador.para(pendente.email)[-1].assunto.lower()
    assert seletivas.criar(pendente.email, dados_seletiva()).id is not None
    with pytest.raises(ErroRegraNegocio, match="já está aprovado"):
        coordenacao.aprovar_tecnico(coordenador.email, pendente.id)


def test_recusar_tecnico(coordenacao, coordenador, pendente, seletivas, tecnico):
    recusado = coordenacao.recusar_tecnico(coordenador.email, pendente.id)

    assert recusado.status is StatusConta.RECUSADA
    with pytest.raises(ErroPermissao, match="não foi aprovada"):
        seletivas.criar(pendente.email, dados_seletiva())
    with pytest.raises(ErroRegraNegocio, match="aguardam aprovação"):
        coordenacao.recusar_tecnico(coordenador.email, tecnico.id)
    # Mudou de ideia: um recusado ainda pode ser aprovado depois.
    assert coordenacao.aprovar_tecnico(coordenador.email, pendente.id).ativo


def test_apenas_a_coordenacao(coordenacao, tecnico, atleta, pendente):
    for usuario in (tecnico, atleta):
        with pytest.raises(ErroPermissao):
            coordenacao.aprovar_tecnico(usuario.email, pendente.id)
        with pytest.raises(ErroPermissao):
            coordenacao.painel(usuario.email)


def test_aprovar_quem_nao_e_tecnico(coordenacao, coordenador, atleta):
    with pytest.raises(ErroNaoEncontrado):
        coordenacao.aprovar_tecnico(coordenador.email, atleta.id)


def test_painel_vazio(coordenacao, coordenador):
    painel = coordenacao.painel(coordenador.email)
    assert (painel.atletas, painel.taxa_aprovacao, painel.taxa_presenca) == (0, None, None)
    assert painel.seletivas == {s: 0 for s in StatusSeletiva}


def test_painel_com_dados(
    coordenacao, coordenador, criar_usuario, criar_seletiva, seletivas, tecnico, pendente, relogio
):
    volei = criar_usuario("v@ufrpe.br", funcao=Funcao.TECNICO, esporte="Vôlei")
    atletas = [criar_usuario(f"a{i}@ufrpe.br") for i in range(1, 6)]
    criar_usuario("vo@ufrpe.br", esporte="Vôlei")

    avaliada = criar_seletiva(dias=1, limite=4)
    for atleta in atletas:  # 4 confirmadas e 1 na espera
        seletivas.inscrever(atleta.email, avaliada.id)
    criar_seletiva(dias=5)
    seletivas.criar(volei.email, dados_seletiva(data_hora=AGORA + timedelta(days=3)))
    cancelada = criar_seletiva(dias=4)
    seletivas.cancelar_seletiva(tecnico.email, cancelada.id)

    relogio.avancar(days=1, hours=1)
    seletiva = seletivas.obter(avaliada.id)
    resultados = [Resultado.APROVADO, Resultado.REPROVADO, Resultado.SUPLENTE, Resultado.AUSENTE]
    for inscricao, resultado in zip(seletiva.confirmadas, resultados, strict=True):
        notas = {} if resultado is Resultado.AUSENTE else {"Desempenho geral": 7}
        seletivas.avaliar(tecnico.email, seletiva.id, inscricao.id, resultado, notas)
    seletivas.publicar_resultado(tecnico.email, seletiva.id)

    painel = coordenacao.painel(coordenador.email)

    assert (painel.atletas, painel.tecnicos_ativos, painel.tecnicos_pendentes) == (6, 2, 1)
    assert painel.seletivas == {
        StatusSeletiva.ABERTA: 2,
        StatusSeletiva.CANCELADA: 1,
        StatusSeletiva.FINALIZADA: 1,
    }
    assert (painel.inscricoes_confirmadas, painel.inscricoes_em_espera) == (4, 1)
    assert painel.resultados[Resultado.APROVADO] == 1
    assert painel.taxa_presenca == 0.75  # 3 de 4 compareceram
    assert painel.taxa_aprovacao == 0.3333  # 1 de 3 presentes
    # Por esporte: sem as canceladas, contando só as inscrições confirmadas.
    assert [(e.esporte, e.seletivas, e.inscricoes) for e in painel.por_esporte] == [
        ("Futsal", 2, 4),
        ("Vôlei", 1, 0),
    ]
