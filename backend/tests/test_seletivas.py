"""Regras das seletivas: criação, edição, inscrição, lista de espera, avaliação e resultado."""

from datetime import datetime, timedelta

import pytest

from tests.conftest import AGORA, SENHA, dados_seletiva
from unidraft.erros import (
    ErroNaoEncontrado,
    ErroPermissao,
    ErroRegraNegocio,
    ErroValidacao,
)
from unidraft.modelos import (
    CRITERIO_PADRAO,
    Funcao,
    Modalidade,
    ModalidadeSeletiva,
    Resultado,
    Situacao,
    StatusInscricao,
    StatusSeletiva,
)
from unidraft.servicos import AlteracaoSeletiva

CRITERIOS = ["Técnica", "Tática", "Condicionamento"]


@pytest.fixture
def atletas(criar_usuario):
    """Cinco atletas de futsal: a1@ufrpe.br (Ana) ... a5@ufrpe.br (Eva)."""
    nomes = ["Ana", "Bia", "Cris", "Duda", "Eva"]
    return [
        criar_usuario(f"a{i}@ufrpe.br", nome=f"{nome} Atleta")
        for i, nome in enumerate(nomes, start=1)
    ]


def emails_confirmados(seletiva):
    return [i.email_atleta for i in seletiva.confirmadas]


def emails_na_espera(seletiva):
    return [i.email_atleta for i in seletiva.lista_espera]


# ------------------------------------------------------------------- criação


def test_criar_seletiva_com_padroes(criar_seletiva, tecnico):
    seletiva = criar_seletiva()

    assert seletiva.id is not None
    assert (seletiva.esporte, seletiva.email_tecnico) == ("Futsal", tecnico.email)
    assert seletiva.criterios == [CRITERIO_PADRAO]
    assert seletiva.prazo_inscricao == seletiva.data_hora
    assert seletiva.status is StatusSeletiva.ABERTA
    assert seletiva.situacao(AGORA) is Situacao.ABERTA


def test_data_sem_fuso_vira_horario_de_recife(seletivas, tecnico):
    seletiva = seletivas.criar(tecnico.email, dados_seletiva(data_hora=datetime(2027, 5, 1, 9)))
    assert seletiva.data_formatada() == "01/05/2027 às 09:00"


@pytest.mark.parametrize(
    ("campos", "trecho"),
    [
        ({"data_hora": AGORA - timedelta(hours=1)}, "futuro"),
        ({"prazo_inscricao": AGORA + timedelta(days=8)}, "depois da seletiva"),
        ({"prazo_inscricao": AGORA - timedelta(hours=1)}, "prazo de inscrição precisa"),
        ({"titulo": "  "}, "título"),
        ({"local": "x"}, "local"),
        ({"limite": 0}, "limite"),
        ({"criterios": ["Técnica", "técnica"]}, "repetir"),
    ],
)
def test_criar_com_dados_invalidos(seletivas, tecnico, campos, trecho):
    with pytest.raises(ErroValidacao, match=trecho):
        seletivas.criar(tecnico.email, dados_seletiva(**campos))


def test_apenas_tecnico_aprovado_cria_seletiva(seletivas, criar_usuario, atleta):
    pendente = criar_usuario("p@ufrpe.br", funcao=Funcao.TECNICO, aprovado=False)
    sem_esporte = criar_usuario("s@ufrpe.br", funcao=Funcao.TECNICO, esporte=None)

    with pytest.raises(ErroPermissao, match="Apenas técnicos"):
        seletivas.criar(atleta.email, dados_seletiva())
    with pytest.raises(ErroPermissao, match="aguarda aprovação"):
        seletivas.criar(pendente.email, dados_seletiva())
    with pytest.raises(ErroRegraNegocio, match="Marque um esporte"):
        seletivas.criar(sem_esporte.email, dados_seletiva())


# ------------------------------------------------------------------- vitrine


def test_listar_abertas_com_filtros(criar_seletiva, seletivas, criar_usuario):
    volei = criar_usuario("v@ufrpe.br", funcao=Funcao.TECNICO, esporte="Vôlei")
    futsal = criar_seletiva(dias=3, titulo="Peneira de futsal", local="Quadra coberta")
    tarde = criar_seletiva(dias=20, modalidade=ModalidadeSeletiva.FEMININO)
    criar_seletiva(dias=5, email_tecnico=volei.email)
    cancelada = criar_seletiva(dias=4)
    seletivas.cancelar_seletiva(cancelada.email_tecnico, cancelada.id)

    def ids(**filtros):
        return [s.id for s in seletivas.listar_abertas(**filtros)]

    assert len(ids()) == 3  # a cancelada não aparece
    assert ids(esporte="Futsal") == [futsal.id, tarde.id]  # por data
    assert ids(modalidade=ModalidadeSeletiva.FEMININO) == [tarde.id]
    assert ids(de=AGORA + timedelta(days=10)) == [tarde.id]
    assert ids(ate=AGORA + timedelta(days=4)) == [futsal.id]
    assert ids(busca="COBERTA") == [futsal.id]
    assert ids(busca="peneira") == [futsal.id]


def test_seletiva_passada_some_da_vitrine(criar_seletiva, seletivas, relogio):
    criar_seletiva(dias=1)
    relogio.avancar(days=2)
    assert seletivas.listar_abertas() == []


def test_listar_disponiveis_respeita_esporte_e_modalidade(
    criar_seletiva, seletivas, criar_usuario, atleta
):
    mista = criar_seletiva(dias=2, modalidade=ModalidadeSeletiva.MISTO)
    masculina = criar_seletiva(dias=3, modalidade=ModalidadeSeletiva.MASCULINO)
    criar_seletiva(dias=4, modalidade=ModalidadeSeletiva.FEMININO)

    assert [s.id for s in seletivas.listar_disponiveis(atleta.email)] == [mista.id, masculina.id]

    sem_esporte = criar_usuario("x@ufrpe.br", esporte=None)
    with pytest.raises(ErroRegraNegocio):
        seletivas.listar_disponiveis(sem_esporte.email)


# ----------------------------------------------------- inscrição e lista de espera


def test_inscrever_confirma_e_avisa_o_tecnico(criar_seletiva, seletivas, atleta, notificador):
    seletiva = criar_seletiva()
    resultado = seletivas.inscrever(atleta.email, seletiva.id)

    assert resultado.inscricao.status is StatusInscricao.CONFIRMADA
    assert emails_confirmados(seletivas.obter(seletiva.id)) == [atleta.email]
    assert notificador.enviados[-1].destinatarios == [seletiva.email_tecnico]
    assert [s.id for s in seletivas.listar_inscricoes(atleta.email)] == [seletiva.id]


def test_seletiva_lotada_coloca_na_lista_de_espera(criar_seletiva, seletivas, atletas, notificador):
    seletiva = criar_seletiva(limite=2)
    for atleta in atletas[:4]:
        seletivas.inscrever(atleta.email, seletiva.id)

    seletiva = seletivas.obter(seletiva.id)
    assert emails_confirmados(seletiva) == ["a1@ufrpe.br", "a2@ufrpe.br"]
    assert emails_na_espera(seletiva) == ["a3@ufrpe.br", "a4@ufrpe.br"]
    assert seletiva.posicao_na_espera("a4@ufrpe.br") == 2
    assert seletiva.situacao(AGORA) is Situacao.LOTADA
    assert "posição 2" in notificador.para("a4@ufrpe.br")[-1].corpo

    with pytest.raises(ErroRegraNegocio, match="lista de espera desta seletiva \\(posição 1\\)"):
        seletivas.inscrever("a3@ufrpe.br", seletiva.id)


def test_cancelar_inscricao_promove_o_primeiro_da_espera(
    criar_seletiva, seletivas, atletas, notificador
):
    seletiva = criar_seletiva(limite=2)
    for atleta in atletas[:4]:
        seletivas.inscrever(atleta.email, seletiva.id)

    seletivas.cancelar_inscricao("a1@ufrpe.br", seletiva.id)

    seletiva = seletivas.obter(seletiva.id)
    assert emails_confirmados(seletiva) == ["a2@ufrpe.br", "a3@ufrpe.br"]
    assert emails_na_espera(seletiva) == ["a4@ufrpe.br"]
    assert "vaga" in notificador.para("a3@ufrpe.br")[-1].assunto.lower()


def test_sair_da_espera_nao_avisa_o_tecnico(criar_seletiva, seletivas, atletas, notificador):
    seletiva = criar_seletiva(limite=1)
    seletivas.inscrever("a1@ufrpe.br", seletiva.id)
    seletivas.inscrever("a2@ufrpe.br", seletiva.id)
    antes = len(notificador.para(seletiva.email_tecnico))

    seletivas.cancelar_inscricao("a2@ufrpe.br", seletiva.id)

    assert len(notificador.para(seletiva.email_tecnico)) == antes
    assert emails_na_espera(seletivas.obter(seletiva.id)) == []


def test_regras_de_inscricao(criar_seletiva, seletivas, criar_usuario, atleta, tecnico):
    seletiva = criar_seletiva(modalidade=ModalidadeSeletiva.FEMININO)
    volei = criar_usuario("v@ufrpe.br", esporte="Vôlei", modalidade=Modalidade.FEMININO)
    sem_esporte = criar_usuario("s@ufrpe.br", esporte=None, modalidade=Modalidade.FEMININO)

    with pytest.raises(ErroPermissao):
        seletivas.inscrever(tecnico.email, seletiva.id)
    with pytest.raises(ErroRegraNegocio, match="modalidade Feminino"):
        seletivas.inscrever(atleta.email, seletiva.id)
    with pytest.raises(ErroRegraNegocio, match="é de Futsal"):
        seletivas.inscrever(volei.email, seletiva.id)
    with pytest.raises(ErroRegraNegocio, match="Marque um esporte"):
        seletivas.inscrever(sem_esporte.email, seletiva.id)
    with pytest.raises(ErroNaoEncontrado):
        seletivas.inscrever(atleta.email, 9999)
    with pytest.raises(ErroRegraNegocio, match="não está inscrito"):
        seletivas.cancelar_inscricao(atleta.email, seletiva.id)


def test_inscricao_duplicada(criar_seletiva, seletivas, atleta):
    seletiva = criar_seletiva()
    seletivas.inscrever(atleta.email, seletiva.id)
    with pytest.raises(ErroRegraNegocio, match="já está inscrito"):
        seletivas.inscrever(atleta.email, seletiva.id)


def test_prazo_de_inscricao(criar_seletiva, seletivas, atleta, relogio):
    seletiva = criar_seletiva(dias=7, prazo_inscricao=AGORA + timedelta(days=2))
    relogio.avancar(days=3)

    assert seletiva.situacao(relogio()) is Situacao.INSCRICOES_ENCERRADAS
    with pytest.raises(ErroRegraNegocio, match="prazo de inscrição"):
        seletivas.inscrever(atleta.email, seletiva.id)


def test_nao_inscreve_em_seletiva_passada_ou_cancelada(criar_seletiva, seletivas, atleta, relogio):
    cancelada = criar_seletiva(dias=5)
    seletivas.cancelar_seletiva(cancelada.email_tecnico, cancelada.id)
    with pytest.raises(ErroRegraNegocio, match="cancelada"):
        seletivas.inscrever(atleta.email, cancelada.id)

    passada = criar_seletiva(dias=1)
    relogio.avancar(days=2)
    with pytest.raises(ErroRegraNegocio, match="já aconteceu"):
        seletivas.inscrever(atleta.email, passada.id)


# ------------------------------------------------------------------- edição


def test_editar_campos(criar_seletiva, seletivas, tecnico):
    seletiva = criar_seletiva()
    alteracao = AlteracaoSeletiva(titulo="Novo título", criterios=CRITERIOS, requisitos="Tênis")

    editada = seletivas.editar(tecnico.email, seletiva.id, alteracao).seletiva

    assert (editada.titulo, editada.criterios, editada.requisitos) == (
        "Novo título",
        CRITERIOS,
        "Tênis",
    )
    assert editada.local == seletiva.local  # o que não foi enviado continua igual


def test_aumentar_o_limite_promove_da_espera(criar_seletiva, seletivas, atletas, tecnico):
    seletiva = criar_seletiva(limite=1)
    for atleta in atletas[:3]:
        seletivas.inscrever(atleta.email, seletiva.id)

    seletiva = seletivas.editar(tecnico.email, seletiva.id, AlteracaoSeletiva(limite=2)).seletiva

    assert emails_confirmados(seletiva) == ["a1@ufrpe.br", "a2@ufrpe.br"]
    assert emails_na_espera(seletiva) == ["a3@ufrpe.br"]


def test_limite_nao_pode_ficar_abaixo_dos_confirmados(criar_seletiva, seletivas, atletas, tecnico):
    seletiva = criar_seletiva(limite=3)
    for atleta in atletas[:3]:
        seletivas.inscrever(atleta.email, seletiva.id)
    with pytest.raises(ErroRegraNegocio, match=r"confirmadas \(3\)"):
        seletivas.editar(tecnico.email, seletiva.id, AlteracaoSeletiva(limite=2))


def test_mudar_data_avisa_inscritos_e_ajusta_o_prazo(
    criar_seletiva, seletivas, atleta, tecnico, notificador
):
    seletiva = criar_seletiva(dias=7)
    seletivas.inscrever(atleta.email, seletiva.id)
    nova_data = AGORA + timedelta(days=3)

    editada = seletivas.editar(tecnico.email, seletiva.id, AlteracaoSeletiva(data_hora=nova_data))

    assert editada.seletiva.prazo_inscricao == nova_data
    assert "atualizada" in notificador.para(atleta.email)[-1].assunto.lower()


def test_mudar_modalidade_com_inscritos_incompativeis(criar_seletiva, seletivas, atleta, tecnico):
    seletiva = criar_seletiva(modalidade=ModalidadeSeletiva.MISTO)
    seletivas.inscrever(atleta.email, seletiva.id)
    alteracao = AlteracaoSeletiva(modalidade=ModalidadeSeletiva.FEMININO)
    with pytest.raises(ErroRegraNegocio, match="outra modalidade: Maria Atleta"):
        seletivas.editar(tecnico.email, seletiva.id, alteracao)


def test_apenas_o_dono_edita_e_so_antes_de_acontecer(
    criar_seletiva, seletivas, criar_usuario, relogio
):
    seletiva = criar_seletiva(dias=1)
    outro = criar_usuario("outro@ufrpe.br", funcao=Funcao.TECNICO)
    with pytest.raises(ErroPermissao, match="outro técnico"):
        seletivas.editar(outro.email, seletiva.id, AlteracaoSeletiva(titulo="Hackeada"))

    relogio.avancar(days=2)
    with pytest.raises(ErroRegraNegocio, match="Só é possível editar"):
        seletivas.editar(seletiva.email_tecnico, seletiva.id, AlteracaoSeletiva(titulo="Tarde"))


# --------------------------------------------------------------- cancelamento


def test_cancelar_seletiva_avisa_todos(criar_seletiva, seletivas, atletas, tecnico, notificador):
    seletiva = criar_seletiva(limite=1)
    seletivas.inscrever("a1@ufrpe.br", seletiva.id)
    seletivas.inscrever("a2@ufrpe.br", seletiva.id)  # espera

    cancelada = seletivas.cancelar_seletiva(tecnico.email, seletiva.id).seletiva

    assert cancelada.status is StatusSeletiva.CANCELADA
    assert notificador.enviados[-1].destinatarios == ["a1@ufrpe.br", "a2@ufrpe.br"]
    with pytest.raises(ErroRegraNegocio, match="já foi cancelada"):
        seletivas.cancelar_seletiva(tecnico.email, seletiva.id)


# ------------------------------------------------------- avaliação e resultado


@pytest.fixture
def seletiva_realizada(criar_seletiva, seletivas, atletas, relogio):
    """Seletiva com 3 confirmados e 1 na espera, cujo horário já chegou."""
    seletiva = criar_seletiva(dias=1, limite=3, criterios=CRITERIOS)
    for atleta in atletas[:4]:
        seletivas.inscrever(atleta.email, seletiva.id)
    relogio.avancar(days=1, hours=1)
    return seletivas.obter(seletiva.id)


def id_inscricao(seletiva, email):
    return seletiva.inscricao_de(email).id


def notas(tecnica, tatica, condicionamento):
    return dict(zip(CRITERIOS, (tecnica, tatica, condicionamento), strict=True))


def test_avaliacao_so_comeca_no_horario(criar_seletiva, seletivas, atleta, tecnico):
    seletiva = criar_seletiva(dias=1)
    seletivas.inscrever(atleta.email, seletiva.id)
    seletiva = seletivas.obter(seletiva.id)
    with pytest.raises(ErroRegraNegocio, match="horário da seletiva"):
        seletivas.avaliar(
            tecnico.email,
            seletiva.id,
            id_inscricao(seletiva, atleta.email),
            Resultado.APROVADO,
            {CRITERIO_PADRAO: 8},
        )


def test_avaliar_atleta(seletivas, seletiva_realizada, tecnico):
    s = seletiva_realizada
    inscricao = seletivas.avaliar(
        tecnico.email,
        s.id,
        id_inscricao(s, "a1@ufrpe.br"),
        Resultado.APROVADO,
        notas(8, 7.5, 9),
        "  Ótima leitura de jogo. ",
    )

    assert inscricao.media == 8.17
    salvo = seletivas.obter(s.id).inscricao_de("a1@ufrpe.br")
    assert (salvo.resultado, salvo.notas, salvo.observacao) == (
        Resultado.APROVADO,
        notas(8, 7.5, 9),
        "Ótima leitura de jogo.",
    )
    assert seletivas.obter(s.id).situacao(seletivas.agora()) is Situacao.EM_AVALIACAO


def test_regras_da_avaliacao(seletivas, seletiva_realizada, tecnico, criar_usuario):
    s = seletiva_realizada
    a1 = id_inscricao(s, "a1@ufrpe.br")

    with pytest.raises(ErroValidacao, match="Falta a nota"):
        seletivas.avaliar(tecnico.email, s.id, a1, Resultado.APROVADO, {"Técnica": 8})
    with pytest.raises(ErroValidacao, match="ausentes não recebem notas"):
        seletivas.avaliar(tecnico.email, s.id, a1, Resultado.AUSENTE, notas(1, 1, 1))
    with pytest.raises(ErroRegraNegocio, match="lista de espera"):
        seletivas.avaliar(tecnico.email, s.id, id_inscricao(s, "a4@ufrpe.br"), Resultado.AUSENTE)
    with pytest.raises(ErroNaoEncontrado):
        seletivas.avaliar(tecnico.email, s.id, 9999, Resultado.AUSENTE)
    outro = criar_usuario("outro@ufrpe.br", funcao=Funcao.TECNICO)
    with pytest.raises(ErroPermissao):
        seletivas.avaliar(outro.email, s.id, a1, Resultado.AUSENTE)


def test_ranking_por_media(seletivas, seletiva_realizada, tecnico):
    s = seletiva_realizada
    seletivas.avaliar(
        tecnico.email, s.id, id_inscricao(s, "a1@ufrpe.br"), Resultado.SUPLENTE, notas(6, 6, 6)
    )
    seletivas.avaliar(tecnico.email, s.id, id_inscricao(s, "a2@ufrpe.br"), Resultado.AUSENTE)
    seletivas.avaliar(
        tecnico.email, s.id, id_inscricao(s, "a3@ufrpe.br"), Resultado.APROVADO, notas(9, 9, 10)
    )

    ranking = seletivas.ranking(tecnico.email, s.id)

    assert [i.email_atleta for i in ranking] == ["a3@ufrpe.br", "a1@ufrpe.br", "a2@ufrpe.br"]


def test_publicar_resultado(seletivas, seletiva_realizada, tecnico, notificador, atletas):
    s = seletiva_realizada
    seletivas.avaliar(
        tecnico.email, s.id, id_inscricao(s, "a1@ufrpe.br"), Resultado.APROVADO, notas(9, 8, 7)
    )
    seletivas.avaliar(
        tecnico.email, s.id, id_inscricao(s, "a2@ufrpe.br"), Resultado.REPROVADO, notas(4, 5, 6)
    )
    with pytest.raises(ErroRegraNegocio, match="Faltam: Cris Atleta"):
        seletivas.publicar_resultado(tecnico.email, s.id)

    seletivas.avaliar(tecnico.email, s.id, id_inscricao(s, "a3@ufrpe.br"), Resultado.AUSENTE)
    finalizada = seletivas.publicar_resultado(tecnico.email, s.id).seletiva

    assert finalizada.status is StatusSeletiva.FINALIZADA
    assert finalizada.situacao(seletivas.agora()) is Situacao.FINALIZADA
    email = notificador.para("a1@ufrpe.br")[-1]
    assert "Resultado: Aprovado(a)" in email.corpo and "Média: 8" in email.corpo
    assert "Resultado: Ausente" in notificador.para("a3@ufrpe.br")[-1].corpo
    assert not any("Resultado" in e.assunto for e in notificador.para("a4@ufrpe.br"))

    with pytest.raises(ErroRegraNegocio, match="já foi publicado"):
        seletivas.avaliar(tecnico.email, s.id, id_inscricao(s, "a1@ufrpe.br"), Resultado.AUSENTE)
    with pytest.raises(ErroRegraNegocio, match="já foi finalizada"):
        seletivas.cancelar_seletiva(tecnico.email, s.id)


def test_inscricoes_detalhadas_traz_o_perfil(seletivas, seletiva_realizada, tecnico, atleta):
    itens = seletivas.inscricoes_detalhadas(tecnico.email, seletiva_realizada.id)

    assert [atleta.email for _, atleta in itens] == [f"a{i}@ufrpe.br" for i in range(1, 5)]
    assert [i.status for i, _ in itens][-1] is StatusInscricao.ESPERA
    with pytest.raises(ErroPermissao):
        seletivas.inscricoes_detalhadas(atleta.email, seletiva_realizada.id)


# ------------------------------------------------------------------ lembretes


def test_lembretes_de_vespera_saem_uma_vez(criar_seletiva, seletivas, atletas, notificador):
    amanha = criar_seletiva(dias=0.5, limite=1)
    criar_seletiva(dias=3)  # longe demais
    seletivas.inscrever("a1@ufrpe.br", amanha.id)
    seletivas.inscrever("a2@ufrpe.br", amanha.id)  # espera: não recebe lembrete

    assert seletivas.enviar_lembretes() == 1
    assert notificador.enviados[-1].destinatarios == ["a1@ufrpe.br"]
    assert seletivas.enviar_lembretes() == 0


def test_mudar_a_data_reativa_o_lembrete(criar_seletiva, seletivas, tecnico, relogio):
    seletiva = criar_seletiva(dias=0.5)
    assert seletivas.enviar_lembretes() == 1

    nova = AlteracaoSeletiva(data_hora=AGORA + timedelta(days=3))
    seletivas.editar(tecnico.email, seletiva.id, nova)
    relogio.avancar(days=2, hours=12)
    assert seletivas.enviar_lembretes() == 1


# ----------------------------------------------------------- exclusão de conta


def test_atleta_excluido_libera_a_vaga(criar_seletiva, seletivas, contas, atletas):
    seletiva = criar_seletiva(limite=1)
    seletivas.inscrever("a1@ufrpe.br", seletiva.id)
    seletivas.inscrever("a2@ufrpe.br", seletiva.id)

    contas.excluir_conta("a1@ufrpe.br", SENHA)

    assert emails_confirmados(seletivas.obter(seletiva.id)) == ["a2@ufrpe.br"]


def test_tecnico_excluido_cancela_seletivas_futuras(
    criar_seletiva, seletivas, contas, atleta, tecnico, notificador
):
    seletiva = criar_seletiva()
    seletivas.inscrever(atleta.email, seletiva.id)

    contas.excluir_conta(tecnico.email, SENHA)

    restante = seletivas.obter(seletiva.id)
    assert restante.status is StatusSeletiva.CANCELADA
    assert "cancelada" in notificador.para(atleta.email)[-1].assunto.lower()


def test_falha_de_email_nao_desfaz_a_inscricao(criar_seletiva, seletivas, atleta, notificador):
    seletiva = criar_seletiva()
    notificador.funcionando = False

    resultado = seletivas.inscrever(atleta.email, seletiva.id)

    assert resultado.notificacao_enviada is False
    assert emails_confirmados(seletivas.obter(seletiva.id)) == [atleta.email]
