"""Seletivas: vitrine pública, criação, cancelamento e inscrições."""

from fastapi import APIRouter, status

from unidraft.api.dependencias import EstadoDep, ServicosDep, UsuarioDep
from unidraft.api.esquemas import (
    Erro,
    InscritoSaida,
    SeletivaAtletaSaida,
    SeletivaEntrada,
    SeletivaSaida,
)
from unidraft.modelos import ModalidadeSeletiva

rotas = APIRouter(prefix="/seletivas", tags=["Seletivas"])

ERROS = {
    403: {"model": Erro, "description": "Sem permissão"},
    404: {"model": Erro, "description": "Seletiva não encontrada"},
    409: {"model": Erro, "description": "Regra de negócio violada"},
}


@rotas.get("", summary="Listar seletivas abertas")
def listar_abertas(
    servicos: ServicosDep,
    estado: EstadoDep,
    esporte: str | None = None,
    modalidade: ModalidadeSeletiva | None = None,
) -> list[SeletivaSaida]:
    """Seletivas futuras e não canceladas. Pública: não exige login."""
    agora = estado.relogio()
    return [
        SeletivaSaida.de(s, agora) for s in servicos.seletivas.listar_abertas(esporte, modalidade)
    ]


@rotas.get("/{id_seletiva}", responses={404: ERROS[404]}, summary="Detalhar seletiva")
def detalhar(id_seletiva: int, servicos: ServicosDep, estado: EstadoDep) -> SeletivaSaida:
    """Detalhes de uma seletiva. Pública: não exige login."""
    return SeletivaSaida.de(servicos.seletivas.obter(id_seletiva), estado.relogio())


@rotas.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={403: ERROS[403], 409: ERROS[409]},
    summary="Criar seletiva",
)
def criar(
    dados: SeletivaEntrada, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaSaida:
    """Técnico: cria uma seletiva do esporte marcado no seu perfil."""
    seletiva = servicos.seletivas.criar(
        usuario.email, dados.data_hora, dados.limite, dados.modalidade
    )
    return SeletivaSaida.de(seletiva, estado.relogio())


@rotas.post("/{id_seletiva}/cancelamento", responses=ERROS, summary="Cancelar seletiva")
def cancelar(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaSaida:
    """Técnico dono: cancela a seletiva e avisa os inscritos por e-mail."""
    resultado = servicos.seletivas.cancelar_seletiva(usuario.email, id_seletiva)
    return SeletivaSaida.de(resultado.seletiva, estado.relogio())


@rotas.get(
    "/{id_seletiva}/inscritos",
    responses={403: ERROS[403], 404: ERROS[404]},
    summary="Listar inscritos",
)
def listar_inscritos(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep
) -> list[InscritoSaida]:
    """Técnico dono: atletas inscritos, na ordem de inscrição."""
    return [
        InscritoSaida(nome=u.nome, email=u.email, modalidade=u.modalidade)
        for u in servicos.seletivas.inscritos(usuario.email, id_seletiva)
    ]


@rotas.post(
    "/{id_seletiva}/inscricao",
    status_code=status.HTTP_201_CREATED,
    responses=ERROS,
    summary="Inscrever-se",
)
def inscrever(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaAtletaSaida:
    """Atleta: inscreve-se na seletiva (o técnico é avisado por e-mail)."""
    resultado = servicos.seletivas.inscrever(usuario.email, id_seletiva)
    return SeletivaAtletaSaida.para_atleta(resultado.seletiva, estado.relogio(), usuario.email)


@rotas.delete("/{id_seletiva}/inscricao", responses=ERROS, summary="Cancelar inscrição")
def cancelar_inscricao(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaAtletaSaida:
    """Atleta: cancela a própria inscrição (o técnico é avisado por e-mail)."""
    resultado = servicos.seletivas.cancelar_inscricao(usuario.email, id_seletiva)
    return SeletivaAtletaSaida.para_atleta(resultado.seletiva, estado.relogio(), usuario.email)
