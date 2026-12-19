"""Converte os erros de domínio em respostas HTTP."""

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from unidraft.erros import (
    ErroAutenticacao,
    ErroNaoEncontrado,
    ErroPermissao,
    ErroRegraNegocio,
    ErroUnidraft,
    ErroValidacao,
)

STATUS_POR_ERRO: dict[type[ErroUnidraft], int] = {
    ErroValidacao: 422,
    ErroAutenticacao: 401,
    ErroPermissao: 403,
    ErroNaoEncontrado: 404,
    ErroRegraNegocio: 409,
}


def status_http(erro: ErroUnidraft) -> int:
    for classe in type(erro).__mro__:
        if classe in STATUS_POR_ERRO:
            return STATUS_POR_ERRO[classe]
    return 400


def registrar_tratadores(app: FastAPI) -> None:
    @app.exception_handler(ErroUnidraft)
    async def tratar_erro_dominio(_request: Request, erro: ErroUnidraft) -> JSONResponse:
        status = status_http(erro)
        cabecalhos = {"WWW-Authenticate": "Bearer"} if status == 401 else None
        return JSONResponse({"detail": str(erro)}, status_code=status, headers=cabecalhos)
