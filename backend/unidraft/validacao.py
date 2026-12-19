"""Validação e normalização de dados de entrada.

Cada função devolve o valor já normalizado ou lança ErroValidacao com uma
mensagem pronta para exibir ao usuário.
"""

import re

from unidraft.erros import ErroValidacao

PADRAO_EMAIL = re.compile(r"^[a-z0-9]+(?:[._-][a-z0-9]+)*@ufrpe\.br$")
CARACTERES_EXTRAS_NOME = "-'"

TAM_MIN_NOME = 3
TAM_MAX_NOME = 100
TAM_MIN_SENHA = 8
# O bcrypt só considera os primeiros 72 bytes; limitamos antes disso.
TAM_MAX_SENHA = 64
LIMITE_MAX_PARTICIPANTES = 500
MAX_CRITERIOS = 10
NOTA_MINIMA = 0.0
NOTA_MAXIMA = 10.0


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


def validar_limite(limite: int) -> int:
    if limite < 1:
        raise ErroValidacao("O limite deve ser de pelo menos 1 participante.")
    if limite > LIMITE_MAX_PARTICIPANTES:
        raise ErroValidacao(f"O limite máximo é de {LIMITE_MAX_PARTICIPANTES} participantes.")
    return limite


def validar_texto(valor: str, campo: str, minimo: int = 0, maximo: int = 2000) -> str:
    """Texto livre: remove espaços das pontas e confere o tamanho."""
    valor = valor.strip()
    if len(valor) < minimo:
        if not valor:
            raise ErroValidacao(f"{campo} não pode ficar vazio.")
        raise ErroValidacao(f"{campo} deve ter no mínimo {minimo} caracteres.")
    if len(valor) > maximo:
        raise ErroValidacao(f"{campo} deve ter no máximo {maximo} caracteres.")
    return valor


def validar_criterios(criterios: list[str]) -> list[str]:
    """Critérios de avaliação: de 1 a 10, sem repetição."""
    limpos = [validar_texto(c, "Cada critério", 2, 50) for c in criterios]
    if not limpos:
        raise ErroValidacao("Informe pelo menos um critério de avaliação.")
    if len(limpos) > MAX_CRITERIOS:
        raise ErroValidacao(f"Use no máximo {MAX_CRITERIOS} critérios de avaliação.")
    if len({c.casefold() for c in limpos}) != len(limpos):
        raise ErroValidacao("Os critérios de avaliação não podem se repetir.")
    return limpos


def validar_notas(notas: dict[str, float], criterios: list[str]) -> dict[str, float]:
    """Uma nota de 0 a 10 para cada critério da seletiva."""
    faltando = [c for c in criterios if c not in notas]
    if faltando:
        raise ErroValidacao(f"Falta a nota de: {', '.join(faltando)}.")
    extras = [c for c in notas if c not in criterios]
    if extras:
        raise ErroValidacao(f"Critério que não existe nesta seletiva: {', '.join(extras)}.")
    for criterio, nota in notas.items():
        if not NOTA_MINIMA <= nota <= NOTA_MAXIMA:
            raise ErroValidacao(f"A nota de {criterio} deve estar entre 0 e 10.")
    return {c: round(float(notas[c]), 2) for c in criterios}


def validar_periodo(periodo: int) -> int:
    if not 1 <= periodo <= 14:
        raise ErroValidacao("O período deve estar entre 1 e 14.")
    return periodo


def validar_altura(altura_cm: int) -> int:
    if not 100 <= altura_cm <= 250:
        raise ErroValidacao("A altura deve estar entre 100 e 250 cm.")
    return altura_cm
