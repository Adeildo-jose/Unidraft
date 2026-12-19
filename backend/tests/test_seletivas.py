from datetime import timedelta

import pytest

from tests.conftest import AGORA
from unidraft.erros import ErroNaoEncontrado, ErroPermissao, ErroRegraNegocio, ErroValidacao
from unidraft.modelos import Funcao, Modalidade, ModalidadeSeletiva, StatusSeletiva


class TestCriar:
    def test_cria_com_esporte_do_tecnico(self, criar_seletiva, tecnico):
        seletiva = criar_seletiva(limite=5)
        assert seletiva.id is not None
        assert (seletiva.esporte, seletiva.limite) == ("Futsal", 5)
        assert seletiva.nome_tecnico == "João Técnico"
        assert seletiva.email_tecnico == tecnico.email
        assert seletiva.status is StatusSeletiva.ABERTA

    def test_atleta_nao_pode_criar(self, seletivas, atleta):
        with pytest.raises(ErroPermissao):
            seletivas.criar(atleta.email, AGORA + timedelta(days=1), 5, ModalidadeSeletiva.MISTO)

    def test_tecnico_sem_esporte(self, seletivas, criar_usuario):
        sem_esporte = criar_usuario("sem.esporte@ufrpe.br", funcao=Funcao.TECNICO, esporte=None)
        with pytest.raises(ErroRegraNegocio, match="Marque um esporte"):
            seletivas.criar(
                sem_esporte.email, AGORA + timedelta(days=1), 5, ModalidadeSeletiva.MISTO
            )

    def test_data_no_passado(self, seletivas, tecnico):
        with pytest.raises(ErroValidacao, match="futuro"):
            seletivas.criar(tecnico.email, AGORA - timedelta(hours=1), 5, ModalidadeSeletiva.MISTO)

    def test_ids_nunca_se_repetem_apos_cancelamento(self, seletivas, criar_seletiva, tecnico):
        primeira = criar_seletiva()
        segunda = criar_seletiva()
        seletivas.cancelar_seletiva(tecnico.email, segunda.id)
        terceira = criar_seletiva()
        assert len({primeira.id, segunda.id, terceira.id}) == 3


class TestListar:
    def test_filtra_esporte_modalidade_e_data(
        self, seletivas, criar_seletiva, atleta, criar_usuario, relogio
    ):
        outro = criar_usuario("outro.tecnico@ufrpe.br", funcao=Funcao.TECNICO, esporte="Vôlei")
        mista = criar_seletiva(dias=10)
        masculina = criar_seletiva(dias=5, modalidade=ModalidadeSeletiva.MASCULINO)
        criar_seletiva(modalidade=ModalidadeSeletiva.FEMININO)  # modalidade diferente
        criar_seletiva(email_tecnico=outro.email)  # esporte diferente
        amanha = criar_seletiva(dias=1)

        relogio.avancar(days=2)  # "amanha" já passou

        ids = [s.id for s in seletivas.listar_disponiveis(atleta.email)]
        assert ids == [masculina.id, mista.id]  # ordenadas por data
        assert amanha.id not in ids

    def test_esconde_canceladas(self, seletivas, criar_seletiva, atleta, tecnico):
        seletiva = criar_seletiva()
        seletivas.cancelar_seletiva(tecnico.email, seletiva.id)
        assert seletivas.listar_disponiveis(atleta.email) == []

    def test_atleta_sem_esporte(self, seletivas, criar_usuario):
        sem_esporte = criar_usuario("sem.esporte@ufrpe.br", esporte=None)
        with pytest.raises(ErroRegraNegocio):
            seletivas.listar_disponiveis(sem_esporte.email)


class TestInscrever:
    def test_inscreve_e_avisa_o_tecnico(
        self, seletivas, criar_seletiva, atleta, tecnico, notificador
    ):
        seletiva = criar_seletiva()

        resultado = seletivas.inscrever("Maria.Atleta@ufrpe.br", seletiva.id)

        assert resultado.seletiva.inscritos == [atleta.email]
        assert resultado.notificacao_enviada
        email = notificador.enviados[-1]
        assert email.destinatarios == [tecnico.email]
        assert "Maria Atleta" in email.corpo
        assert [s.id for s in seletivas.listar_inscricoes(atleta.email)] == [seletiva.id]

    def test_falha_no_email_nao_desfaz_a_inscricao(
        self, seletivas, criar_seletiva, atleta, notificador
    ):
        notificador.funcionando = False
        seletiva = criar_seletiva()
        resultado = seletivas.inscrever(atleta.email, seletiva.id)
        assert not resultado.notificacao_enviada
        assert seletivas.listar_inscricoes(atleta.email)

    def test_nao_inscreve_duas_vezes(self, seletivas, criar_seletiva, atleta):
        seletiva = criar_seletiva()
        seletivas.inscrever(atleta.email, seletiva.id)
        with pytest.raises(ErroRegraNegocio, match="já está inscrito"):
            seletivas.inscrever(atleta.email, seletiva.id)

    def test_seletiva_lotada(self, seletivas, criar_seletiva, atleta, criar_usuario):
        seletiva = criar_seletiva(limite=1)
        seletivas.inscrever(atleta.email, seletiva.id)
        outro = criar_usuario("outro.atleta@ufrpe.br")
        with pytest.raises(ErroRegraNegocio, match="lotada"):
            seletivas.inscrever(outro.email, seletiva.id)

    def test_modalidade_incompativel(self, seletivas, criar_seletiva, atleta):
        seletiva = criar_seletiva(modalidade=ModalidadeSeletiva.FEMININO)
        with pytest.raises(ErroRegraNegocio, match="modalidade Feminino"):
            seletivas.inscrever(atleta.email, seletiva.id)

    def test_esporte_diferente(self, seletivas, criar_seletiva, criar_usuario):
        nadador = criar_usuario("nadador@ufrpe.br", esporte="Natação")
        seletiva = criar_seletiva()
        with pytest.raises(ErroRegraNegocio, match="Futsal"):
            seletivas.inscrever(nadador.email, seletiva.id)

    def test_seletiva_que_ja_aconteceu(self, seletivas, criar_seletiva, atleta, relogio):
        seletiva = criar_seletiva(dias=1)
        relogio.avancar(days=2)
        with pytest.raises(ErroRegraNegocio, match="já aconteceu"):
            seletivas.inscrever(atleta.email, seletiva.id)

    def test_seletiva_cancelada(self, seletivas, criar_seletiva, atleta, tecnico):
        seletiva = criar_seletiva()
        seletivas.cancelar_seletiva(tecnico.email, seletiva.id)
        with pytest.raises(ErroRegraNegocio, match="cancelada"):
            seletivas.inscrever(atleta.email, seletiva.id)

    def test_tecnico_nao_se_inscreve(self, seletivas, criar_seletiva, tecnico):
        seletiva = criar_seletiva()
        with pytest.raises(ErroPermissao):
            seletivas.inscrever(tecnico.email, seletiva.id)

    def test_seletiva_inexistente(self, seletivas, atleta):
        with pytest.raises(ErroNaoEncontrado):
            seletivas.inscrever(atleta.email, 99)

    def test_atleta_feminina_em_seletiva_mista(self, seletivas, criar_seletiva, criar_usuario):
        atleta = criar_usuario("ana.lima@ufrpe.br", modalidade=Modalidade.FEMININO)
        seletiva = criar_seletiva(modalidade=ModalidadeSeletiva.MISTO)
        assert seletivas.inscrever(atleta.email, seletiva.id).seletiva.inscritos == [atleta.email]


class TestCancelarInscricao:
    def test_cancela_libera_vaga_e_avisa(
        self, seletivas, criar_seletiva, atleta, tecnico, notificador
    ):
        seletiva = criar_seletiva(limite=1)
        seletivas.inscrever(atleta.email, seletiva.id)

        resultado = seletivas.cancelar_inscricao(atleta.email, seletiva.id)

        assert resultado.seletiva.vagas_restantes == 1
        assert notificador.enviados[-1].destinatarios == [tecnico.email]
        assert seletivas.listar_inscricoes(atleta.email) == []

    def test_sem_inscricao(self, seletivas, criar_seletiva, atleta):
        seletiva = criar_seletiva()
        with pytest.raises(ErroRegraNegocio, match="não está inscrito"):
            seletivas.cancelar_inscricao(atleta.email, seletiva.id)

    def test_depois_que_aconteceu(self, seletivas, criar_seletiva, atleta, relogio):
        seletiva = criar_seletiva(dias=1)
        seletivas.inscrever(atleta.email, seletiva.id)
        relogio.avancar(days=2)
        with pytest.raises(ErroRegraNegocio):
            seletivas.cancelar_inscricao(atleta.email, seletiva.id)


class TestCancelarSeletiva:
    def test_avisa_cada_inscrito(
        self, seletivas, criar_seletiva, atleta, criar_usuario, tecnico, notificador
    ):
        seletiva = criar_seletiva()
        outro = criar_usuario("outro.atleta@ufrpe.br")
        seletivas.inscrever(atleta.email, seletiva.id)
        seletivas.inscrever(outro.email, seletiva.id)

        resultado = seletivas.cancelar_seletiva(tecnico.email, seletiva.id)

        assert resultado.seletiva.status is StatusSeletiva.CANCELADA
        assert notificador.enviados[-1].destinatarios == [atleta.email, outro.email]
        # Continua no histórico do técnico, marcada como cancelada.
        assert seletivas.listar_do_tecnico(tecnico.email)[0].cancelada

    def test_apenas_o_dono_cancela(self, seletivas, criar_seletiva, criar_usuario):
        seletiva = criar_seletiva()
        intruso = criar_usuario("intruso@ufrpe.br", funcao=Funcao.TECNICO)
        with pytest.raises(ErroPermissao):
            seletivas.cancelar_seletiva(intruso.email, seletiva.id)

    def test_nao_cancela_duas_vezes(self, seletivas, criar_seletiva, tecnico):
        seletiva = criar_seletiva()
        seletivas.cancelar_seletiva(tecnico.email, seletiva.id)
        with pytest.raises(ErroRegraNegocio, match="já foi cancelada"):
            seletivas.cancelar_seletiva(tecnico.email, seletiva.id)
