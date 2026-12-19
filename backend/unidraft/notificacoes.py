"""Envio de notificações por e-mail."""

from __future__ import annotations

import logging
import smtplib
from collections.abc import Iterable
from email.message import EmailMessage
from typing import Protocol

from unidraft.config import Config

logger = logging.getLogger(__name__)


class Notificador(Protocol):
    def enviar(self, destinatarios: Iterable[str], assunto: str, corpo: str) -> bool:
        """Envia a mensagem a cada destinatário. Devolve True se todos receberam."""
        ...


class NotificadorNulo:
    """Usado quando o e-mail não está configurado: não envia nada."""

    def enviar(self, destinatarios: Iterable[str], assunto: str, corpo: str) -> bool:
        return False


class NotificadorSmtp:
    def __init__(
        self, host: str, porta: int, usuario: str, senha: str, remetente: str, timeout: float = 10.0
    ) -> None:
        self.host = host
        self.porta = porta
        self.usuario = usuario
        self.senha = senha
        self.remetente = remetente
        self.timeout = timeout

    def enviar(self, destinatarios: Iterable[str], assunto: str, corpo: str) -> bool:
        destinatarios = list(destinatarios)
        if not destinatarios:
            return True
        try:
            with smtplib.SMTP_SSL(self.host, self.porta, timeout=self.timeout) as smtp:
                smtp.login(self.usuario, self.senha)
                for destinatario in destinatarios:
                    # Uma mensagem nova para cada pessoa: assim ninguém vê o e-mail
                    # dos outros, e os cabeçalhos "To" não se acumulam.
                    mensagem = EmailMessage()
                    mensagem["Subject"] = assunto
                    mensagem["From"] = self.remetente
                    mensagem["To"] = destinatario
                    mensagem.set_content(corpo)
                    smtp.send_message(mensagem)
        except (smtplib.SMTPException, OSError):
            logger.exception("Falha ao enviar e-mail '%s'", assunto)
            return False
        return True


def criar_notificador(config: Config) -> Notificador:
    if not config.email_habilitado:
        return NotificadorNulo()
    return NotificadorSmtp(
        host=config.smtp_host,
        porta=config.smtp_porta,
        usuario=config.smtp_usuario,
        senha=config.smtp_senha,
        remetente=config.email_remetente,
    )
