"""Funções de entrada e saída no terminal."""

from __future__ import annotations

import getpass
import os
import sys
import time
from collections.abc import Callable, Sequence
from typing import TypeVar

from unidraft.erros import ErroValidacao

try:
    import pwinput
except ImportError:  # pragma: no cover - dependência opcional
    pwinput = None

T = TypeVar("T")
LINHA = "_" * 50
VOLTAR = "0"


def limpar() -> None:
    os.system("cls" if os.name == "nt" else "clear")


def titulo(texto: str) -> None:
    limpar()
    print(LINHA)
    print(f"\n{texto}")
    print(LINHA)


def aviso(texto: str, espera: float = 1.5) -> None:
    print(f"\n{texto}")
    time.sleep(espera)


def pausar() -> None:
    input("\nPressione ENTER para continuar...")


def ler_senha(rotulo: str) -> str:
    if not sys.stdin.isatty():
        # Entrada redirecionada (scripts, alguns terminais de IDE): não há como mascarar.
        return input(rotulo)
    if pwinput is not None:
        return pwinput.pwinput(prompt=rotulo, mask="*")
    return getpass.getpass(rotulo)


def escolher(opcoes: Sequence[tuple[str, T]], rotulo_voltar: str = "Voltar") -> T | None:
    """Mostra um menu numerado e devolve o valor escolhido (None para voltar)."""
    print()
    for numero, (texto, _) in enumerate(opcoes, start=1):
        print(f"[{numero}] {texto}")
    print(f"[{VOLTAR}] {rotulo_voltar}\n")
    while True:
        escolha = input("Escolha uma opção: ").strip()
        if escolha == VOLTAR:
            return None
        if escolha.isdigit() and 1 <= int(escolha) <= len(opcoes):
            return opcoes[int(escolha) - 1][1]
        print("Opção inválida. Tente novamente.")


def ler_validado(rotulo: str, validar: Callable[[str], T], senha: bool = False) -> T | None:
    """Pede um valor até ele ser válido. Digitar 0 cancela e devolve None."""
    while True:
        texto = ler_senha(rotulo) if senha else input(rotulo)
        if texto.strip() == VOLTAR:
            return None
        try:
            return validar(texto)
        except ErroValidacao as erro:
            print(f"{erro}\n")


def ler_inteiro(rotulo: str) -> int | None:
    """Lê um número inteiro positivo. Digitar 0 cancela e devolve None."""

    def validar(texto: str) -> int:
        texto = texto.strip()
        if not texto.isdigit():
            raise ErroValidacao("Digite apenas números.")
        return int(texto)

    return ler_validado(rotulo, validar)


def confirmar(pergunta: str) -> bool:
    return input(f"{pergunta} (s/n): ").strip().lower() == "s"
