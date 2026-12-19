"""Tokens de acesso JWT."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import jwt

from unidraft.erros import ErroAutenticacao
from unidraft.modelos import Usuario
from unidraft.servicos.seletivas import Relogio
from unidraft.tempo import agora_utc

ALGORITMO = "HS256"
MENSAGEM_TOKEN_INVALIDO = "Sessão inválida ou expirada. Faça login novamente."


class GerenciadorTokens:
    def __init__(
        self, segredo: str, expiracao_minutos: int = 60, relogio: Relogio = agora_utc
    ) -> None:
        self._segredo = segredo
        self.expiracao = timedelta(minutes=expiracao_minutos)
        self._agora = relogio

    def criar(self, usuario: Usuario) -> str:
        agora = self._agora()
        dados = {
            "sub": str(usuario.id),
            "funcao": usuario.funcao.value,
            "iat": agora,
            "exp": agora + self.expiracao,
        }
        return jwt.encode(dados, self._segredo, algorithm=ALGORITMO)

    def ler(self, token: str) -> int:
        """Devolve o id do usuário dono do token, ou lança ErroAutenticacao."""
        try:
            dados = jwt.decode(
                token,
                self._segredo,
                algorithms=[ALGORITMO],
                # A validade é conferida abaixo com o relógio do serviço (fixo nos
                # testes), e não com o relógio interno da biblioteca.
                options={"require": ["sub", "exp"], "verify_exp": False, "verify_iat": False},
            )
            expira_em = datetime.fromtimestamp(dados["exp"], UTC)
            id_usuario = int(dados["sub"])
        except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
            raise ErroAutenticacao(MENSAGEM_TOKEN_INVALIDO) from None
        if expira_em <= self._agora():
            raise ErroAutenticacao(MENSAGEM_TOKEN_INVALIDO)
        return id_usuario
