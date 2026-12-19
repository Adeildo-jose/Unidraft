"""Seletivas: criação, edição, inscrições, lista de espera, avaliação e resultado."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timedelta

from unidraft import mensagens
from unidraft.erros import ErroNaoEncontrado, ErroPermissao, ErroRegraNegocio, ErroValidacao
from unidraft.modelos import (
    CRITERIO_PADRAO,
    Inscricao,
    ModalidadeSeletiva,
    Resultado,
    Seletiva,
    StatusConta,
    StatusInscricao,
    StatusSeletiva,
    Usuario,
)
from unidraft.notificacoes import Notificador
from unidraft.repositorios import RepositorioSeletivas, RepositorioUsuarios
from unidraft.tempo import agora_utc, garantir_fuso
from unidraft.validacao import (
    normalizar_email,
    validar_criterios,
    validar_limite,
    validar_notas,
    validar_texto,
)

Relogio = Callable[[], datetime]
ANTECEDENCIA_LEMBRETE = timedelta(hours=24)


@dataclass(frozen=True)
class DadosSeletiva:
    titulo: str
    local: str
    data_hora: datetime
    limite: int
    modalidade: ModalidadeSeletiva
    prazo_inscricao: datetime | None = None  # sem prazo: até o horário da seletiva
    descricao: str = ""
    requisitos: str = ""
    criterios: list[str] | None = None


@dataclass(frozen=True)
class AlteracaoSeletiva:
    """Campos a alterar; os que ficarem None continuam como estão."""

    titulo: str | None = None
    local: str | None = None
    data_hora: datetime | None = None
    prazo_inscricao: datetime | None = None
    limite: int | None = None
    modalidade: ModalidadeSeletiva | None = None
    descricao: str | None = None
    requisitos: str | None = None
    criterios: list[str] | None = None


@dataclass(frozen=True)
class ResultadoAcao:
    """O que uma ação produziu e se as notificações por e-mail foram enviadas."""

    seletiva: Seletiva
    inscricao: Inscricao | None = None
    notificacao_enviada: bool = True


class ServicoSeletivas:
    def __init__(
        self,
        seletivas: RepositorioSeletivas,
        usuarios: RepositorioUsuarios,
        notificador: Notificador,
        relogio: Relogio = agora_utc,
    ) -> None:
        self._seletivas = seletivas
        self._usuarios = usuarios
        self._notificador = notificador
        self._agora = relogio

    def agora(self) -> datetime:
        """Data e hora atuais segundo o relógio do serviço (fixo nos testes)."""
        return self._agora()

    # ------------------------------------------------------------------ público

    def listar_abertas(
        self,
        esporte: str | None = None,
        modalidade: ModalidadeSeletiva | None = None,
        de: datetime | None = None,
        ate: datetime | None = None,
        busca: str | None = None,
    ) -> list[Seletiva]:
        """Seletivas futuras e não canceladas (vitrine pública)."""
        return self._seletivas.listar(
            esporte=esporte,
            modalidades=[modalidade] if modalidade else None,
            ativas_em=self._agora(),
            de=garantir_fuso(de) if de else None,
            ate=garantir_fuso(ate) if ate else None,
            busca=busca,
        )

    def obter(self, id_seletiva: int) -> Seletiva:
        return self._seletiva(id_seletiva)

    # ----------------------------------------------------------------- técnico

    def criar(self, email_tecnico: str, dados: DadosSeletiva) -> Seletiva:
        tecnico = self._usuario(email_tecnico)
        if not tecnico.eh_tecnico:
            raise ErroPermissao("Apenas técnicos podem criar seletivas.")
        if tecnico.status is StatusConta.PENDENTE:
            raise ErroPermissao("Sua conta de técnico ainda aguarda aprovação da coordenação.")
        if tecnico.status is StatusConta.RECUSADA:
            raise ErroPermissao("Sua conta de técnico não foi aprovada pela coordenação.")
        if not tecnico.esporte:
            raise ErroRegraNegocio("Marque um esporte no seu perfil antes de criar uma seletiva.")

        data_hora = garantir_fuso(dados.data_hora)
        seletiva = Seletiva(
            titulo=dados.titulo,
            descricao=dados.descricao,
            esporte=tecnico.esporte,
            modalidade=dados.modalidade,
            local=dados.local,
            requisitos=dados.requisitos,
            data_hora=data_hora,
            prazo_inscricao=garantir_fuso(dados.prazo_inscricao or data_hora),
            limite=dados.limite,
            criterios=list(dados.criterios or [CRITERIO_PADRAO]),
            email_tecnico=tecnico.email,
            nome_tecnico=tecnico.nome,
        )
        self._validar(seletiva)
        if seletiva.prazo_inscricao <= self._agora():
            raise ErroValidacao("O prazo de inscrição precisa estar no futuro.")
        return self._seletivas.salvar(seletiva)

    def editar(
        self, email_tecnico: str, id_seletiva: int, alteracao: AlteracaoSeletiva
    ) -> ResultadoAcao:
        seletiva = self._seletiva_do_tecnico(email_tecnico, id_seletiva, bloquear=True)
        if not seletiva.esta_ativa(self._agora()):
            raise ErroRegraNegocio(
                "Só é possível editar seletivas abertas que ainda não aconteceram."
            )

        data_antiga, local_antigo = seletiva.data_hora, seletiva.local
        for campo in ("titulo", "local", "descricao", "requisitos", "limite", "modalidade"):
            valor = getattr(alteracao, campo)
            if valor is not None:
                setattr(seletiva, campo, valor)
        if alteracao.criterios is not None:
            seletiva.criterios = list(alteracao.criterios)
        if alteracao.data_hora is not None:
            seletiva.data_hora = garantir_fuso(alteracao.data_hora)
        if alteracao.prazo_inscricao is not None:
            seletiva.prazo_inscricao = garantir_fuso(alteracao.prazo_inscricao)
        elif alteracao.data_hora is not None and seletiva.prazo_inscricao > seletiva.data_hora:
            seletiva.prazo_inscricao = seletiva.data_hora

        self._validar(seletiva)
        if len(seletiva.confirmadas) > seletiva.limite:
            raise ErroRegraNegocio(
                "O limite não pode ser menor que o número de inscrições confirmadas "
                f"({len(seletiva.confirmadas)})."
            )
        if alteracao.modalidade is not None:
            self._conferir_modalidade_dos_inscritos(seletiva)
        if seletiva.data_hora != data_antiga:
            seletiva.lembrete_enviado = False

        promovidas = self._promover_da_espera(seletiva)
        self._seletivas.salvar(seletiva)

        enviada = self._avisar_promovidas(seletiva, promovidas)
        if seletiva.data_hora != data_antiga or seletiva.local != local_antigo:
            avisados = [i.email_atleta for i in seletiva.inscricoes]
            enviada &= self._notificar(avisados, *mensagens.seletiva_alterada(seletiva))
        return ResultadoAcao(seletiva, notificacao_enviada=enviada)

    def listar_do_tecnico(self, email_tecnico: str) -> list[Seletiva]:
        return self._seletivas.listar(email_tecnico=email_tecnico)

    def inscricoes_detalhadas(
        self, email_tecnico: str, id_seletiva: int
    ) -> list[tuple[Inscricao, Usuario]]:
        """Inscrições com o perfil de cada atleta: confirmadas e depois a lista de espera."""
        seletiva = self._seletiva_do_tecnico(email_tecnico, id_seletiva)
        ordem = seletiva.confirmadas + seletiva.lista_espera
        atletas = {u.email: u for u in self._usuarios.obter_varios(i.email_atleta for i in ordem)}
        return [(i, atletas[i.email_atleta]) for i in ordem if i.email_atleta in atletas]

    def ranking(self, email_tecnico: str, id_seletiva: int) -> list[Inscricao]:
        """Confirmadas por média (maior primeiro); depois ausentes e não avaliadas."""
        seletiva = self._seletiva_do_tecnico(email_tecnico, id_seletiva)

        def chave(inscricao: Inscricao) -> tuple[int, float]:
            if inscricao.resultado is None:
                return (2, 0.0)
            if inscricao.resultado is Resultado.AUSENTE:
                return (1, 0.0)
            return (0, -(inscricao.media or 0.0))

        return sorted(seletiva.confirmadas, key=chave)

    def cancelar_seletiva(self, email_tecnico: str, id_seletiva: int) -> ResultadoAcao:
        seletiva = self._seletiva_do_tecnico(email_tecnico, id_seletiva)
        if seletiva.cancelada:
            raise ErroRegraNegocio("Esta seletiva já foi cancelada.")
        if seletiva.finalizada:
            raise ErroRegraNegocio("Esta seletiva já foi finalizada.")
        if seletiva.ja_ocorreu(self._agora()):
            raise ErroRegraNegocio("Esta seletiva já aconteceu e não pode ser cancelada.")
        return self._cancelar(seletiva)

    # ----------------------------------------------------- avaliação e resultado

    def avaliar(
        self,
        email_tecnico: str,
        id_seletiva: int,
        id_inscricao: int,
        resultado: Resultado,
        notas: dict[str, float] | None = None,
        observacao: str = "",
    ) -> Inscricao:
        """Registra presença, notas por critério e o resultado de um atleta."""
        seletiva = self._seletiva_do_tecnico(email_tecnico, id_seletiva, bloquear=True)
        self._exigir_em_avaliacao(seletiva)
        inscricao = next((i for i in seletiva.inscricoes if i.id == id_inscricao), None)
        if inscricao is None:
            raise ErroNaoEncontrado(f"Inscrição #{id_inscricao} não encontrada nesta seletiva.")
        if not inscricao.confirmada:
            raise ErroRegraNegocio("Atletas da lista de espera não participam da avaliação.")

        notas = notas or {}
        if resultado is Resultado.AUSENTE:
            if notas:
                raise ErroValidacao("Atletas ausentes não recebem notas.")
        else:
            notas = validar_notas(notas, seletiva.criterios)

        inscricao.resultado = resultado
        inscricao.notas = notas
        inscricao.observacao = validar_texto(observacao, "A observação", 0, 500)
        self._seletivas.salvar(seletiva)
        return inscricao

    def publicar_resultado(self, email_tecnico: str, id_seletiva: int) -> ResultadoAcao:
        """Finaliza a seletiva e envia o resultado a cada atleta avaliado."""
        seletiva = self._seletiva_do_tecnico(email_tecnico, id_seletiva, bloquear=True)
        self._exigir_em_avaliacao(seletiva)
        pendentes = [i.nome_atleta for i in seletiva.confirmadas if not i.avaliada]
        if pendentes:
            raise ErroRegraNegocio(
                f"Avalie todos os atletas antes de publicar. Faltam: {', '.join(pendentes)}."
            )

        seletiva.status = StatusSeletiva.FINALIZADA
        self._seletivas.salvar(seletiva)
        enviada = True
        for inscricao in seletiva.confirmadas:
            email = mensagens.resultado_publicado(seletiva, inscricao)
            enviada &= self._notificar([inscricao.email_atleta], *email)
        return ResultadoAcao(seletiva, notificacao_enviada=enviada)

    # ------------------------------------------------------------------ atleta

    def listar_disponiveis(self, email_atleta: str) -> list[Seletiva]:
        """Seletivas futuras e abertas do esporte e da modalidade do atleta."""
        atleta = self._usuario(email_atleta)
        if not atleta.esporte:
            raise ErroRegraNegocio("Marque um esporte no seu perfil para ver as seletivas.")
        return self._seletivas.listar(
            esporte=atleta.esporte,
            modalidades=ModalidadeSeletiva.compativeis_com(atleta.modalidade),
            ativas_em=self._agora(),
        )

    def listar_inscricoes(self, email_atleta: str) -> list[Seletiva]:
        """Todas as seletivas em que o atleta se inscreveu, inclusive as passadas."""
        return self._seletivas.listar(email_inscrito=email_atleta)

    def inscrever(self, email_atleta: str, id_seletiva: int) -> ResultadoAcao:
        """Inscreve o atleta; se não houver vaga, ele entra na lista de espera."""
        atleta = self._usuario(email_atleta)
        if not atleta.eh_atleta:
            raise ErroPermissao("Apenas atletas podem se inscrever em seletivas.")
        # Trava a seletiva até o fim da transação para a contagem de vagas ser exata.
        seletiva = self._seletiva(id_seletiva, bloquear=True)
        agora = self._agora()

        if seletiva.cancelada:
            raise ErroRegraNegocio("Esta seletiva foi cancelada.")
        if seletiva.finalizada or seletiva.ja_ocorreu(agora):
            raise ErroRegraNegocio("Esta seletiva já aconteceu.")
        if not seletiva.inscricoes_abertas(agora):
            raise ErroRegraNegocio("O prazo de inscrição desta seletiva terminou.")
        if not atleta.esporte:
            raise ErroRegraNegocio("Marque um esporte no seu perfil antes de se inscrever.")
        if seletiva.esporte != atleta.esporte:
            raise ErroRegraNegocio(
                f"Esta seletiva é de {seletiva.esporte}, e o esporte do seu perfil é "
                f"{atleta.esporte}."
            )
        if not seletiva.modalidade.aceita(atleta.modalidade):
            raise ErroRegraNegocio(f"Esta seletiva é da modalidade {seletiva.modalidade}.")
        existente = seletiva.inscricao_de(atleta.email)
        if existente and existente.em_espera:
            posicao = seletiva.posicao_na_espera(atleta.email)
            raise ErroRegraNegocio(
                f"Você já está na lista de espera desta seletiva (posição {posicao})."
            )
        if existente:
            raise ErroRegraNegocio("Você já está inscrito nesta seletiva.")

        status = StatusInscricao.ESPERA if seletiva.lotada else StatusInscricao.CONFIRMADA
        inscricao = Inscricao(email_atleta=atleta.email, nome_atleta=atleta.nome, status=status)
        seletiva.inscricoes.append(inscricao)
        self._seletivas.salvar(seletiva)

        if inscricao.em_espera:
            posicao = seletiva.posicao_na_espera(atleta.email) or 0
            enviada = self._notificar(
                [atleta.email], *mensagens.entrou_na_espera(seletiva, posicao)
            )
        else:
            enviada = self._notificar(
                [seletiva.email_tecnico], *mensagens.inscricao_realizada(seletiva, atleta)
            )
        return ResultadoAcao(seletiva, inscricao, enviada)

    def cancelar_inscricao(self, email_atleta: str, id_seletiva: int) -> ResultadoAcao:
        """Cancela a inscrição; se ela era confirmada, o primeiro da espera assume a vaga."""
        atleta = self._usuario(email_atleta)
        seletiva = self._seletiva(id_seletiva, bloquear=True)
        inscricao = seletiva.inscricao_de(atleta.email)
        if inscricao is None:
            raise ErroRegraNegocio("Você não está inscrito nesta seletiva.")
        if not seletiva.esta_ativa(self._agora()):
            raise ErroRegraNegocio("Esta seletiva já aconteceu, foi finalizada ou foi cancelada.")
        return self._retirar(seletiva, inscricao, atleta)

    # ---------------------------------------------------------------- lembretes

    def enviar_lembretes(self) -> int:
        """Avisa os confirmados das seletivas das próximas 24 h. Devolve quantas foram."""
        agora = self._agora()
        seletivas = self._seletivas.para_lembrete(agora, agora + ANTECEDENCIA_LEMBRETE)
        for seletiva in seletivas:
            destinatarios = [i.email_atleta for i in seletiva.confirmadas]
            self._notificar(destinatarios, *mensagens.lembrete(seletiva))
            seletiva.lembrete_enviado = True
            self._seletivas.salvar(seletiva)
        return len(seletivas)

    # ------------------------------------------------------- exclusão de conta

    def remover_participacao(self, usuario: Usuario) -> None:
        """Desfaz os vínculos de um usuário que está excluindo a conta.

        Atleta: sai das seletivas futuras (com promoção da lista de espera); o resto
        é apagado pelo banco junto com a conta. Técnico: as seletivas futuras dele são
        canceladas e os inscritos são avisados.
        """
        agora = self._agora()
        if usuario.eh_atleta:
            for seletiva in self._seletivas.listar(email_inscrito=usuario.email, ativas_em=agora):
                inscricao = seletiva.inscricao_de(usuario.email)
                if inscricao is not None:
                    self._retirar(seletiva, inscricao, usuario)
        elif usuario.eh_tecnico:
            for seletiva in self._seletivas.listar(email_tecnico=usuario.email, ativas_em=agora):
                self._cancelar(seletiva)

    # ---------------------------------------------------------------- internos

    def _validar(self, seletiva: Seletiva) -> None:
        seletiva.titulo = validar_texto(seletiva.titulo, "O título", 3, 120)
        seletiva.local = validar_texto(seletiva.local, "O local", 3, 200)
        seletiva.descricao = validar_texto(seletiva.descricao, "A descrição", 0, 2000)
        seletiva.requisitos = validar_texto(seletiva.requisitos, "Os requisitos", 0, 1000)
        seletiva.criterios = validar_criterios(seletiva.criterios)
        seletiva.limite = validar_limite(seletiva.limite)
        if seletiva.data_hora <= self._agora():
            raise ErroValidacao("A data da seletiva precisa estar no futuro.")
        if seletiva.prazo_inscricao > seletiva.data_hora:
            raise ErroValidacao("O prazo de inscrição não pode ser depois da seletiva.")

    def _conferir_modalidade_dos_inscritos(self, seletiva: Seletiva) -> None:
        atletas = self._usuarios.obter_varios(i.email_atleta for i in seletiva.inscricoes)
        incompativeis = [a.nome for a in atletas if not seletiva.modalidade.aceita(a.modalidade)]
        if incompativeis:
            raise ErroRegraNegocio(f"Há inscritos de outra modalidade: {', '.join(incompativeis)}.")

    def _exigir_em_avaliacao(self, seletiva: Seletiva) -> None:
        if seletiva.cancelada:
            raise ErroRegraNegocio("Esta seletiva foi cancelada.")
        if seletiva.finalizada:
            raise ErroRegraNegocio("O resultado desta seletiva já foi publicado.")
        if not seletiva.ja_ocorreu(self._agora()):
            raise ErroRegraNegocio("A avaliação só começa no horário da seletiva.")

    def _retirar(self, seletiva: Seletiva, inscricao: Inscricao, atleta: Usuario) -> ResultadoAcao:
        estava_confirmada = inscricao.confirmada
        seletiva.inscricoes.remove(inscricao)
        promovidas = self._promover_da_espera(seletiva)
        self._seletivas.salvar(seletiva)

        enviada = self._avisar_promovidas(seletiva, promovidas)
        if estava_confirmada:
            email = mensagens.inscricao_cancelada(seletiva, atleta)
            enviada &= self._notificar([seletiva.email_tecnico], *email)
        return ResultadoAcao(seletiva, notificacao_enviada=enviada)

    def _promover_da_espera(self, seletiva: Seletiva) -> list[Inscricao]:
        """Confirma os primeiros da lista de espera enquanto houver vaga."""
        promovidas = []
        for inscricao in seletiva.lista_espera:
            if seletiva.lotada:
                break
            inscricao.status = StatusInscricao.CONFIRMADA
            promovidas.append(inscricao)
        return promovidas

    def _avisar_promovidas(self, seletiva: Seletiva, promovidas: list[Inscricao]) -> bool:
        if not promovidas:
            return True
        destinatarios = [i.email_atleta for i in promovidas]
        return self._notificar(destinatarios, *mensagens.vaga_liberada(seletiva))

    def _cancelar(self, seletiva: Seletiva) -> ResultadoAcao:
        seletiva.status = StatusSeletiva.CANCELADA
        self._seletivas.salvar(seletiva)
        avisados = [i.email_atleta for i in seletiva.inscricoes]
        enviada = self._notificar(avisados, *mensagens.seletiva_cancelada(seletiva))
        return ResultadoAcao(seletiva, notificacao_enviada=enviada)

    def _usuario(self, email: str) -> Usuario:
        usuario = self._usuarios.obter(email)
        if usuario is None:
            raise ErroNaoEncontrado("Usuário não encontrado.")
        return usuario

    def _seletiva(self, id_seletiva: int, bloquear: bool = False) -> Seletiva:
        seletiva = self._seletivas.obter(id_seletiva, bloquear=bloquear)
        if seletiva is None:
            raise ErroNaoEncontrado(f"Seletiva #{id_seletiva} não encontrada.")
        return seletiva

    def _seletiva_do_tecnico(
        self, email_tecnico: str, id_seletiva: int, bloquear: bool = False
    ) -> Seletiva:
        seletiva = self._seletiva(id_seletiva, bloquear=bloquear)
        if seletiva.email_tecnico != normalizar_email(email_tecnico):
            raise ErroPermissao("Esta seletiva pertence a outro técnico.")
        return seletiva

    def _notificar(self, destinatarios: list[str], assunto: str, corpo: str) -> bool:
        if not destinatarios:
            return True
        return self._notificador.enviar(destinatarios, assunto, corpo)
