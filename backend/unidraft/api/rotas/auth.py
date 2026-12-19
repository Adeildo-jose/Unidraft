"""Cadastro, login, confirmação de e-mail e recuperação de senha."""

from typing import Annotated

from fastapi import APIRouter, Depends, status
from fastapi.security import OAuth2PasswordRequestForm

from unidraft.api.dependencias import ServicosDep
from unidraft.api.esquemas import (
    CadastroEntrada,
    EmailEntrada,
    Erro,
    RedefinirSenhaEntrada,
    Token,
    TokenEntrada,
    UsuarioSaida,
)

rotas = APIRouter(prefix="/auth", tags=["Autenticação"])


@rotas.post(
    "/cadastro",
    status_code=status.HTTP_201_CREATED,
    responses={409: {"model": Erro, "description": "E-mail já cadastrado"}},
    summary="Criar conta",
)
def cadastrar(dados: CadastroEntrada, servicos: ServicosDep) -> UsuarioSaida:
    """Cria uma conta com e-mail institucional (@ufrpe.br).

    Se a confirmação de e-mail estiver ativa, um link é enviado e o login só funciona
    depois da confirmação. Contas de técnico ficam pendentes até a coordenação aprovar.
    """
    usuario = servicos.contas.cadastrar(
        dados.nome, dados.email, dados.senha, dados.modalidade, dados.funcao
    )
    return UsuarioSaida.de(usuario)


@rotas.post(
    "/login",
    responses={
        401: {"model": Erro, "description": "Credenciais incorretas"},
        403: {"model": Erro, "description": "E-mail ainda não confirmado"},
    },
    summary="Entrar (obter token)",
)
def login(
    formulario: Annotated[OAuth2PasswordRequestForm, Depends()], servicos: ServicosDep
) -> Token:
    """Troca e-mail (campo `username`) e senha por um token de acesso.

    Use o token no cabeçalho `Authorization: Bearer <token>`.
    """
    usuario = servicos.contas.autenticar(formulario.username, formulario.password)
    return Token(
        access_token=servicos.contas.emitir_acesso(usuario),
        expira_em_segundos=int(servicos.contas.opcoes.validade_acesso.total_seconds()),
        usuario=UsuarioSaida.de(usuario),
    )


@rotas.post("/confirmar-email", summary="Confirmar e-mail")
def confirmar_email(dados: TokenEntrada, servicos: ServicosDep) -> UsuarioSaida:
    """Confirma o e-mail com o token do link enviado no cadastro."""
    return UsuarioSaida.de(servicos.contas.confirmar_email(dados.token))


@rotas.post(
    "/reenviar-confirmacao", status_code=status.HTTP_202_ACCEPTED, summary="Reenviar confirmação"
)
def reenviar_confirmacao(dados: EmailEntrada, servicos: ServicosDep) -> None:
    """Reenvia o link de confirmação. Responde igual mesmo se o e-mail não existir."""
    servicos.contas.reenviar_confirmacao(dados.email)


@rotas.post("/recuperar-senha", status_code=status.HTTP_202_ACCEPTED, summary="Esqueci minha senha")
def recuperar_senha(dados: EmailEntrada, servicos: ServicosDep) -> None:
    """Envia um link para criar uma nova senha (válido por 30 minutos, uma vez).

    Responde igual mesmo se o e-mail não existir, para não revelar quem tem conta.
    """
    servicos.contas.solicitar_redefinicao_senha(dados.email)


@rotas.post("/redefinir-senha", status_code=status.HTTP_204_NO_CONTENT, summary="Criar nova senha")
def redefinir_senha(dados: RedefinirSenhaEntrada, servicos: ServicosDep) -> None:
    """Define a nova senha com o token do link. As sessões abertas são encerradas."""
    servicos.contas.redefinir_senha(dados.token, dados.nova_senha)
