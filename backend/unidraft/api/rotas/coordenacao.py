"""Coordenação de esportes: aprovação de técnicos e painel."""

from fastapi import APIRouter

from unidraft.api.dependencias import ServicosDep, UsuarioDep
from unidraft.api.esquemas import Erro, PainelSaida, UsuarioSaida
from unidraft.modelos import StatusConta

rotas = APIRouter(
    prefix="/coordenacao",
    tags=["Coordenação"],
    responses={403: {"model": Erro, "description": "Apenas a coordenação"}},
)


@rotas.get("/tecnicos", summary="Listar técnicos")
def listar_tecnicos(
    usuario: UsuarioDep, servicos: ServicosDep, status: StatusConta | None = None
) -> list[UsuarioSaida]:
    """Técnicos cadastrados; use `status=pendente` para ver quem aguarda aprovação."""
    tecnicos = servicos.coordenacao.listar_tecnicos(usuario.email, status)
    return [UsuarioSaida.de(t) for t in tecnicos]


@rotas.post("/tecnicos/{id_tecnico}/aprovacao", summary="Aprovar técnico")
def aprovar_tecnico(id_tecnico: int, usuario: UsuarioDep, servicos: ServicosDep) -> UsuarioSaida:
    """Libera o técnico para criar seletivas e o avisa por e-mail."""
    return UsuarioSaida.de(servicos.coordenacao.aprovar_tecnico(usuario.email, id_tecnico))


@rotas.post("/tecnicos/{id_tecnico}/recusa", summary="Recusar técnico")
def recusar_tecnico(id_tecnico: int, usuario: UsuarioDep, servicos: ServicosDep) -> UsuarioSaida:
    """Recusa um técnico pendente e o avisa por e-mail."""
    return UsuarioSaida.de(servicos.coordenacao.recusar_tecnico(usuario.email, id_tecnico))


@rotas.get("/painel", summary="Painel de indicadores")
def painel(usuario: UsuarioDep, servicos: ServicosDep) -> PainelSaida:
    """Números gerais: usuários, seletivas, inscrições, aprovação e presença por esporte."""
    return PainelSaida.de(servicos.coordenacao.painel(usuario.email))
