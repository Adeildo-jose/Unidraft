"""Configuração lida de variáveis de ambiente (e do arquivo backend/.env)."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

DIRETORIO_BACKEND = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    diretorio_dados: Path
    smtp_host: str = "smtp.gmail.com"
    smtp_porta: int = 465
    smtp_usuario: str = ""
    smtp_senha: str = ""
    email_remetente: str = ""

    @property
    def email_habilitado(self) -> bool:
        return bool(self.smtp_usuario and self.smtp_senha)


def carregar_config() -> Config:
    load_dotenv(DIRETORIO_BACKEND / ".env")
    diretorio = Path(os.getenv("UNIDRAFT_DIRETORIO_DADOS", "data"))
    if not diretorio.is_absolute():
        # Relativo à pasta backend/, e não à pasta de onde o programa foi chamado.
        diretorio = DIRETORIO_BACKEND / diretorio
    usuario = os.getenv("UNIDRAFT_SMTP_USUARIO", "")
    return Config(
        diretorio_dados=diretorio,
        smtp_host=os.getenv("UNIDRAFT_SMTP_HOST", "smtp.gmail.com"),
        smtp_porta=int(os.getenv("UNIDRAFT_SMTP_PORTA", "465")),
        smtp_usuario=usuario,
        smtp_senha=os.getenv("UNIDRAFT_SMTP_SENHA", ""),
        email_remetente=os.getenv("UNIDRAFT_EMAIL_REMETENTE", "") or usuario,
    )
