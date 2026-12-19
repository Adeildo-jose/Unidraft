"""Tokens assinados (JWT): login, confirmação de e-mail e redefinição de senha."""

from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum

import jwt

from unidraft.erros import ErroAutenticacao
from unidraft.modelos import Usuario
from unidraft.tempo import agora_utc

ALGORITMO = "HS256"
MENSAGEM_TOKEN_INVALIDO = "Link ou sessão inválidos ou expirados."


class Finalidade(StrEnum):
    ACESSO = "acesso"
    CONFIRMAR_EMAIL = "confirmar_email"
    REDEFINIR_SENHA = "redefinir_senha"


def impressao_da_senha(senha_hash: str) -> str:
    """Resumo da senha atual guardado no token.

    Quando a senha muda, o resumo muda: sessões antigas deixam de valer e um link
    de redefinição de senha só pode ser usado uma vez.
    """
    return hashlib.sha256(senha_hash.encode()).hexdigest()[:16]


@dataclass(frozen=True)
class TokenLido:
    id_usuario: int
    impressao: str

    def pertence_a(self, usuario: Usuario) -> bool:
        return usuario.id == self.id_usuario and self.impressao == impressao_da_senha(
            usuario.senha_hash
        )


class GerenciadorTokens:
    def __init__(self, segredo: str, relogio=agora_utc) -> None:
        self._segredo = segredo
        self._agora = relogio

    def criar(self, usuario: Usuario, finalidade: Finalidade, validade: timedelta) -> str:
        agora = self._agora()
        dados = {
            "sub": str(usuario.id),
            "fin": finalidade.value,
            "fp": impressao_da_senha(usuario.senha_hash),
            "iat": agora,
            "exp": agora + validade,
        }
        return jwt.encode(dados, self._segredo, algorithm=ALGORITMO)

    def ler(self, token: str, finalidade: Finalidade) -> TokenLido:
        """Confere assinatura, finalidade e validade; lança ErroAutenticacao se falhar."""
        try:
            dados = jwt.decode(
                token,
                self._segredo,
                algorithms=[ALGORITMO],
                # A validade é conferida abaixo com o relógio do serviço (fixo nos
                # testes), e não com o relógio interno da biblioteca.
                options={
                    "require": ["sub", "exp", "fin", "fp"],
                    "verify_exp": False,
                    "verify_iat": False,
                },
            )
            expira_em = datetime.fromtimestamp(dados["exp"], UTC)
            lido = TokenLido(id_usuario=int(dados["sub"]), impressao=str(dados["fp"]))
        except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
            raise ErroAutenticacao(MENSAGEM_TOKEN_INVALIDO) from None
        # Um token de confirmação de e-mail não pode ser usado como login, e vice-versa.
        if dados["fin"] != finalidade.value or expira_em <= self._agora():
            raise ErroAutenticacao(MENSAGEM_TOKEN_INVALIDO)
        return lido
