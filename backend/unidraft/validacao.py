"""Validação e normalização de dados de entrada.

Cada função devolve o valor já normalizado ou lança ErroValidacao com uma
mensagem pronta para exibir ao usuário.
"""

import re
from datetime import datetime

from unidraft.erros import ErroValidacao
from unidraft.tempo import FUSO_LOCAL

PADRAO_EMAIL = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*@ufrpe\.br$")
CARACTERES_EXTRAS_NOME = "-'"

TAM_MIN_NOME = 3
TAM_MAX_NOME = 100
TAM_MIN_SENHA = 8
# O bcrypt só considera os primeiros 72 bytes; limitamos antes disso.
TAM_MAX_SENHA = 64
LIMITE_MAX_PARTICIPANTES = 500
FORMATO_DATA_HORA = "%d/%m/%Y %H:%M"


def normalizar_email(email: str) -> str:
    """E-mails não diferenciam maiúsculas: comparamos sempre em minúsculas."""
    return email.strip().lower()


def validar_nome(nome: str) -> str:
    nome = " ".join(nome.split())
    if not nome:
        raise ErroValidacao("O nome não pode ser vazio.")
    sem_extras = nome.replace(" ", "")
    for caractere in CARACTERES_EXTRAS_NOME:
        sem_extras = sem_extras.replace(caractere, "")
    if not sem_extras.isalpha():
        raise ErroValidacao("O nome só pode conter letras, espaços, hífen e apóstrofo.")
    if len(nome) < TAM_MIN_NOME:
        raise ErroValidacao(f"O nome deve ter no mínimo {TAM_MIN_NOME} caracteres.")
    if len(nome) > TAM_MAX_NOME:
        raise ErroValidacao(f"O nome deve ter no máximo {TAM_MAX_NOME} caracteres.")
    return nome


def validar_email(email: str) -> str:
    email = normalizar_email(email)
    if not email:
        raise ErroValidacao("O e-mail não pode ser vazio.")
    if not PADRAO_EMAIL.match(email):
        raise ErroValidacao(
            "E-mail inválido. Use seu e-mail institucional: nome.sobrenome@ufrpe.br"
        )
    return email


def validar_senha(senha: str) -> str:
    if not senha:
        raise ErroValidacao("A senha não pode ser vazia.")
    if len(senha) < TAM_MIN_SENHA:
        raise ErroValidacao(f"A senha deve ter pelo menos {TAM_MIN_SENHA} caracteres.")
    if len(senha) > TAM_MAX_SENHA:
        raise ErroValidacao(f"A senha deve ter no máximo {TAM_MAX_SENHA} caracteres.")
    if not any(c.isupper() for c in senha):
        raise ErroValidacao("A senha deve conter pelo menos 1 letra maiúscula.")
    if not any(c.islower() for c in senha):
        raise ErroValidacao("A senha deve conter pelo menos 1 letra minúscula.")
    if not any(c.isdigit() for c in senha):
        raise ErroValidacao("A senha deve conter pelo menos 1 número.")
    if not any(not c.isalnum() and not c.isspace() for c in senha):
        raise ErroValidacao("A senha deve conter pelo menos 1 caractere especial (ex.: !@#$%).")
    return senha


def validar_data_hora(texto: str, agora: datetime) -> datetime:
    """Converte "dd/mm/aaaa hh:mm" (horário de Recife) em datetime, exigindo data futura."""
    texto = " ".join(texto.split())
    try:
        data_hora = datetime.strptime(texto, FORMATO_DATA_HORA).replace(tzinfo=FUSO_LOCAL)
    except ValueError:
        raise ErroValidacao(
            "Data inválida. Use o formato dd/mm/aaaa hh:mm (ex.: 15/03/2027 14:00)."
        ) from None
    if data_hora <= agora:
        raise ErroValidacao("A data da seletiva precisa estar no futuro.")
    return data_hora


def validar_limite(limite: int) -> int:
    if limite < 1:
        raise ErroValidacao("O limite deve ser de pelo menos 1 participante.")
    if limite > LIMITE_MAX_PARTICIPANTES:
        raise ErroValidacao(f"O limite máximo é de {LIMITE_MAX_PARTICIPANTES} participantes.")
    return limite
