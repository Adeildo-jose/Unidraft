"""Textos dos e-mails enviados pelo sistema."""

from unidraft.modelos import Seletiva, Usuario

ASSINATURA = "\n\nAtenciosamente,\nEquipe Unidraft"


def _detalhes(seletiva: Seletiva) -> str:
    return (
        f"Seletiva #{seletiva.id}\n"
        f"Esporte: {seletiva.esporte} ({seletiva.modalidade})\n"
        f"Data: {seletiva.data_formatada()}\n"
        f"Inscritos: {len(seletiva.inscritos)}/{seletiva.limite}"
    )


def inscricao_realizada(seletiva: Seletiva, atleta: Usuario) -> tuple[str, str]:
    assunto = f"Nova inscrição na seletiva #{seletiva.id}"
    corpo = (
        f"Olá,\n\n{atleta.nome} ({atleta.email}) se inscreveu na sua seletiva.\n\n"
        f"{_detalhes(seletiva)}{ASSINATURA}"
    )
    return assunto, corpo


def inscricao_cancelada(seletiva: Seletiva, atleta: Usuario) -> tuple[str, str]:
    assunto = f"Inscrição cancelada na seletiva #{seletiva.id}"
    corpo = (
        f"Olá,\n\n{atleta.nome} ({atleta.email}) cancelou a inscrição na sua seletiva.\n\n"
        f"{_detalhes(seletiva)}{ASSINATURA}"
    )
    return assunto, corpo


def seletiva_cancelada(seletiva: Seletiva) -> tuple[str, str]:
    assunto = f"Seletiva #{seletiva.id} cancelada"
    corpo = (
        "Olá,\n\nInformamos que a seletiva em que você estava inscrito(a) foi cancelada "
        f"pelo técnico.\n\n{_detalhes(seletiva)}{ASSINATURA}"
    )
    return assunto, corpo
