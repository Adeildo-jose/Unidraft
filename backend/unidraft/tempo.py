"""Datas e horários. Tudo é guardado em UTC e exibido no horário de Recife."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

FUSO_LOCAL = ZoneInfo("America/Recife")


def agora_utc() -> datetime:
    return datetime.now(UTC)


def garantir_fuso(data_hora: datetime) -> datetime:
    """Datas sem fuso horário são interpretadas como horário de Recife."""
    if data_hora.tzinfo is None:
        return data_hora.replace(tzinfo=FUSO_LOCAL)
    return data_hora


def para_local(data_hora: datetime) -> datetime:
    return garantir_fuso(data_hora).astimezone(FUSO_LOCAL)
