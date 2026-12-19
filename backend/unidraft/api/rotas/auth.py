"""Cadastro e login."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from unidraft.api.dependencias import EstadoDep, ServicosDep
from unidraft.api.esquemas import CadastroEntrada, Erro, Token, UsuarioSaida

rotas = APIRouter(prefix="/auth", tags=["Autenticação"])


@rotas.post(
    "/cadastro",
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": Erro, "description": "E-mail já cadastrado"}},
    summary="Criar conta",
)
def cadastrar(dados: CadastroEntrada, servicos: ServicosDep) -> UsuarioSaida:
    """Cria uma conta com e-mail institucional (@ufrpe.br)."""
    usuario = servicos.contas.cadastrar(
        dados.nome, dados.email, dados.senha, dados.modalidade, dados.funcao
    )
    return UsuarioSaida.de(usuario)


@rotas.post(
    "/login",
    responses={401: {"model": Erro, "description": "Credenciais incorretas"}},
    summary="Entrar (obter token)",
)
def login(
    formulario: Annotated[OAuth2PasswordRequestForm, Depends()],
    servicos: ServicosDep,
    estado: EstadoDep,
) -> Token:
    """Troca e-mail (campo `username`) e senha por um token de acesso.

    Use o token no cabeçalho `Authorization: Bearer <token>`.
    """
    usuario = servicos.contas.autenticar(formulario.username, formulario.password)
    return Token(
        access_token=estado.tokens.criar(usuario),
        expira_em_segundos=int(estado.tokens.expiracao.total_seconds()),
        usuario=UsuarioSaida.de(usuario),
    )
