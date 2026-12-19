"""Regras de negócio do Unidraft, independentes da interface (CLI ou API)."""

from unidraft.servicos.contas import ServicoContas
from unidraft.servicos.seletivas import Resultado, ServicoSeletivas

__all__ = ["Resultado", "ServicoContas", "ServicoSeletivas"]
