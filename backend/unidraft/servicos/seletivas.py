"""Criação de seletivas, inscrições e cancelamentos."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from unidraft import mensagens
from unidraft.erros import ErroNaoEncontrado, ErroPermissao, ErroRegraNegocio, ErroValidacao
from unidraft.modelos import ModalidadeSeletiva, Seletiva, StatusSeletiva, Usuario
from unidraft.notificacoes import Notificador
from unidraft.repositorios import RepositorioSeletivas, RepositorioUsuarios
from unidraft.validacao import normalizar_email, validar_limite

Relogio = Callable[[], datetime]


@dataclass(frozen=True)
class Resultado:
    """Resultado de uma ação que dispara notificação por e-mail."""

    seletiva: Seletiva
    notificacao_enviada: bool


class ServicoSeletivas:
    def __init__(
        self,
        seletivas: RepositorioSeletivas,
        usuarios: RepositorioUsuarios,
        notificador: Notificador,
        relogio: Relogio = datetime.now,
    ) -> None:
        self._seletivas = seletivas
        self._usuarios = usuarios
        self._notificador = notificador
        self._agora = relogio

    def agora(self) -> datetime:
        """Data e hora atuais segundo o relógio do serviço (fixo nos testes)."""
        return self._agora()

    # ----------------------------------------------------------------- técnico

    def criar(
        self,
        email_tecnico: str,
        data_hora: datetime,
        limite: int,
        modalidade: ModalidadeSeletiva,
    ) -> Seletiva:
        tecnico = self._usuario(email_tecnico)
        if not tecnico.eh_tecnico:
            raise ErroPermissao("Apenas técnicos podem criar seletivas.")
        if not tecnico.esporte:
            raise ErroRegraNegocio("Marque um esporte no seu perfil antes de criar uma seletiva.")
        if data_hora <= self._agora():
            raise ErroValidacao("A data da seletiva precisa estar no futuro.")

        seletiva = Seletiva(
            id=self._seletivas.proximo_id(),
            esporte=tecnico.esporte,
            modalidade=modalidade,
            data_hora=data_hora,
            limite=validar_limite(limite),
            email_tecnico=tecnico.email,
        )
        self._seletivas.salvar(seletiva)
        return seletiva

    def listar_do_tecnico(self, email_tecnico: str) -> list[Seletiva]:
        email = normalizar_email(email_tecnico)
        minhas = [s for s in self._seletivas.listar() if s.email_tecnico == email]
        return sorted(minhas, key=lambda s: s.data_hora)

    def cancelar_seletiva(self, email_tecnico: str, id_seletiva: int) -> Resultado:
        seletiva = self._seletiva(id_seletiva)
        if seletiva.email_tecnico != normalizar_email(email_tecnico):
            raise ErroPermissao("Você só pode cancelar as suas próprias seletivas.")
        if seletiva.cancelada:
            raise ErroRegraNegocio("Esta seletiva já foi cancelada.")
        if seletiva.ja_ocorreu(self._agora()):
            raise ErroRegraNegocio("Esta seletiva já aconteceu e não pode ser cancelada.")
        return self._cancelar(seletiva)

    # ------------------------------------------------------------------ atleta

    def listar_disponiveis(self, email_atleta: str) -> list[Seletiva]:
        """Seletivas futuras e abertas do esporte e da modalidade do atleta."""
        atleta = self._usuario(email_atleta)
        if not atleta.esporte:
            raise ErroRegraNegocio("Marque um esporte no seu perfil para ver as seletivas.")
        agora = self._agora()
        disponiveis = [
            s
            for s in self._seletivas.listar()
            if s.esporte == atleta.esporte
            and s.esta_ativa(agora)
            and s.modalidade.aceita(atleta.modalidade)
        ]
        return sorted(disponiveis, key=lambda s: s.data_hora)

    def listar_inscricoes(self, email_atleta: str) -> list[Seletiva]:
        """Inscrições do atleta em seletivas que ainda vão acontecer."""
        email = normalizar_email(email_atleta)
        agora = self._agora()
        inscricoes = [
            s for s in self._seletivas.listar() if email in s.inscritos and s.esta_ativa(agora)
        ]
        return sorted(inscricoes, key=lambda s: s.data_hora)

    def inscrever(self, email_atleta: str, id_seletiva: int) -> Resultado:
        atleta = self._usuario(email_atleta)
        if not atleta.eh_atleta:
            raise ErroPermissao("Apenas atletas podem se inscrever em seletivas.")
        seletiva = self._seletiva(id_seletiva)

        if seletiva.cancelada:
            raise ErroRegraNegocio("Esta seletiva foi cancelada.")
        if seletiva.ja_ocorreu(self._agora()):
            raise ErroRegraNegocio("Esta seletiva já aconteceu.")
        if not atleta.esporte:
            raise ErroRegraNegocio("Marque um esporte no seu perfil antes de se inscrever.")
        if seletiva.esporte != atleta.esporte:
            raise ErroRegraNegocio(
                f"Esta seletiva é de {seletiva.esporte}, e o esporte do seu perfil é {atleta.esporte}."
            )
        if not seletiva.modalidade.aceita(atleta.modalidade):
            raise ErroRegraNegocio(f"Esta seletiva é da modalidade {seletiva.modalidade}.")
        if atleta.email in seletiva.inscritos:
            raise ErroRegraNegocio("Você já está inscrito nesta seletiva.")
        if seletiva.lotada:
            raise ErroRegraNegocio("Esta seletiva está lotada.")

        seletiva.inscritos.append(atleta.email)
        self._seletivas.salvar(seletiva)
        enviada = self._notificar(
            [seletiva.email_tecnico], *mensagens.inscricao_realizada(seletiva, atleta)
        )
        return Resultado(seletiva, enviada)

    def cancelar_inscricao(self, email_atleta: str, id_seletiva: int) -> Resultado:
        atleta = self._usuario(email_atleta)
        seletiva = self._seletiva(id_seletiva)
        if atleta.email not in seletiva.inscritos:
            raise ErroRegraNegocio("Você não está inscrito nesta seletiva.")
        if not seletiva.esta_ativa(self._agora()):
            raise ErroRegraNegocio("Esta seletiva já aconteceu ou foi cancelada.")

        seletiva.inscritos.remove(atleta.email)
        self._seletivas.salvar(seletiva)
        enviada = self._notificar(
            [seletiva.email_tecnico], *mensagens.inscricao_cancelada(seletiva, atleta)
        )
        return Resultado(seletiva, enviada)

    # ------------------------------------------------------- exclusão de conta

    def remover_participacao(self, usuario: Usuario) -> None:
        """Desfaz os vínculos de um usuário que está excluindo a conta.

        Atleta: sai de todas as seletivas (o técnico é avisado nas que ainda vão
        acontecer). Técnico: as seletivas futuras dele são canceladas e os inscritos
        são avisados.
        """
        agora = self._agora()
        for seletiva in self._seletivas.listar():
            if usuario.eh_atleta and usuario.email in seletiva.inscritos:
                seletiva.inscritos.remove(usuario.email)
                self._seletivas.salvar(seletiva)
                if seletiva.esta_ativa(agora):
                    self._notificar(
                        [seletiva.email_tecnico], *mensagens.inscricao_cancelada(seletiva, usuario)
                    )
            elif (
                usuario.eh_tecnico
                and seletiva.email_tecnico == usuario.email
                and seletiva.esta_ativa(agora)
            ):
                self._cancelar(seletiva)

    # ---------------------------------------------------------------- internos

    def _cancelar(self, seletiva: Seletiva) -> Resultado:
        seletiva.status = StatusSeletiva.CANCELADA
        self._seletivas.salvar(seletiva)
        enviada = self._notificar(seletiva.inscritos, *mensagens.seletiva_cancelada(seletiva))
        return Resultado(seletiva, enviada)

    def _usuario(self, email: str) -> Usuario:
        usuario = self._usuarios.obter(email)
        if usuario is None:
            raise ErroNaoEncontrado("Usuário não encontrado.")
        return usuario

    def _seletiva(self, id_seletiva: int) -> Seletiva:
        seletiva = self._seletivas.obter(id_seletiva)
        if seletiva is None:
            raise ErroNaoEncontrado(f"Seletiva #{id_seletiva} não encontrada.")
        return seletiva

    def _notificar(self, destinatarios: list[str], assunto: str, corpo: str) -> bool:
        return self._notificador.enviar(destinatarios, assunto, corpo)
