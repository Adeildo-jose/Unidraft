"""Configuração lida de variáveis de ambiente (e do arquivo backend/.env)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DIRETORIO_BACKEND = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    diretorio_dados: Path
    database_url: str
    jwt_segredo: str = ""
    jwt_expiracao_minutos: int = 60
    cors_origens: tuple[str, ...] = ("http://localhost:5173",)
    url_frontend: str = "http://localhost:5173"
    # None: exige só quando o envio de e-mail está configurado.
    exigir_confirmacao_email: bool | None = None
    smtp_host: str = "smtp.gmail.com"
    smtp_porta: int = 465
    smtp_usuario: str = ""
    smtp_senha: str = ""
    email_remetente: str = ""

    @property
    def email_habilitado(self) -> bool:
        return bool(self.smtp_usuario and self.smtp_senha)

    @property
    def confirmacao_email_obrigatoria(self) -> bool:
        if self.exigir_confirmacao_email is None:
            return self.email_habilitado
        return self.exigir_confirmacao_email


def _booleano(valor: str | None) -> bool | None:
    if not valor:
        return None
    return valor.strip().lower() in ("1", "true", "sim", "yes")


def _lista(valor: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in valor.split(",") if item.strip())


def carregar_config() -> Config:
    load_dotenv(DIRETORIO_BACKEND / ".env")
    diretorio = Path(os.getenv("UNIDRAFT_DIRETORIO_DADOS") or "data")
    if not diretorio.is_absolute():
        # Relativo à pasta backend/, e não à pasta de onde o programa foi chamado.
        diretorio = DIRETORIO_BACKEND / diretorio
    usuario = os.getenv("UNIDRAFT_SMTP_USUARIO", "")
    return Config(
        diretorio_dados=diretorio,
        database_url=os.getenv("UNIDRAFT_DATABASE_URL")
        or f"sqlite:///{(diretorio / 'unidraft.db').as_posix()}",
        jwt_segredo=os.getenv("UNIDRAFT_JWT_SEGREDO", ""),
        jwt_expiracao_minutos=int(os.getenv("UNIDRAFT_JWT_EXPIRACAO_MINUTOS") or "60"),
        cors_origens=_lista(os.getenv("UNIDRAFT_CORS_ORIGENS") or "http://localhost:5173"),
        url_frontend=os.getenv("UNIDRAFT_URL_FRONTEND") or "http://localhost:5173",
        exigir_confirmacao_email=_booleano(os.getenv("UNIDRAFT_EXIGIR_CONFIRMACAO_EMAIL")),
        smtp_host=os.getenv("UNIDRAFT_SMTP_HOST") or "smtp.gmail.com",
        smtp_porta=int(os.getenv("UNIDRAFT_SMTP_PORTA") or "465"),
        smtp_usuario=usuario,
        smtp_senha=os.getenv("UNIDRAFT_SMTP_SENHA", ""),
        email_remetente=os.getenv("UNIDRAFT_EMAIL_REMETENTE") or usuario,
    )
