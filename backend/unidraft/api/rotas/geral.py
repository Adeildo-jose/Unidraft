"""Rotas gerais: catálogo de esportes e verificação de saúde."""

from fastapi import APIRouter
from sqlalchemy import text

from unidraft.api.dependencias import SessaoDep
from unidraft.api.esquemas import EsportesSaida
from unidraft.esportes import ESPORTES_COLETIVOS, ESPORTES_INDIVIDUAIS

rotas = APIRouter(tags=["Geral"])


@rotas.get("/esportes", summary="Listar esportes")
def listar_esportes() -> EsportesSaida:
    """Esportes disponíveis na UFRPE."""
    return EsportesSaida(individuais=list(ESPORTES_INDIVIDUAIS), coletivos=list(ESPORTES_COLETIVOS))


@rotas.get("/saude", summary="Verificar saúde da API")
def verificar_saude(sessao: SessaoDep) -> dict[str, str]:
    """Usada por monitoramento e deploy: confirma que a API e o banco respondem."""
    sessao.execute(text("SELECT 1"))
    return {"status": "ok"}
