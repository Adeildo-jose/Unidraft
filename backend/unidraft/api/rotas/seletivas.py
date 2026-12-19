"""Seletivas: vitrine pública, gestão pelo técnico, inscrições e avaliação."""

from __future__ import annotations

import csv
import io
from datetime import datetime

from fastapi import APIRouter, Response, status

from unidraft.api.dependencias import EstadoDep, ServicosDep, UsuarioDep
from unidraft.api.esquemas import (
    AvaliacaoEntrada,
    AvaliacaoSaida,
    Erro,
    InscricaoTecnicoSaida,
    PosicaoRanking,
    SeletivaAtletaSaida,
    SeletivaAtualizacao,
    SeletivaEntrada,
    SeletivaSaida,
)
from unidraft.modelos import ModalidadeSeletiva
from unidraft.servicos import AlteracaoSeletiva, DadosSeletiva
from unidraft.tempo import para_local

rotas = APIRouter(prefix="/seletivas", tags=["Seletivas"])

ERROS = {
    403: {"model": Erro, "description": "Sem permissão"},
    404: {"model": Erro, "description": "Não encontrado"},
    409: {"model": Erro, "description": "Regra de negócio violada"},
}

# ------------------------------------------------------------------- público


@rotas.get("", summary="Listar seletivas abertas")
def listar_abertas(
    servicos: ServicosDep,
    estado: EstadoDep,
    esporte: str | None = None,
    modalidade: ModalidadeSeletiva | None = None,
    de: datetime | None = None,
    ate: datetime | None = None,
    busca: str | None = None,
) -> list[SeletivaSaida]:
    """Seletivas futuras e não canceladas, por data. Pública: não exige login.

    `busca` procura no título, na descrição e no local; `de` e `ate` filtram a data.
    """
    agora = estado.relogio()
    seletivas = servicos.seletivas.listar_abertas(esporte, modalidade, de, ate, busca)
    return [SeletivaSaida.de(s, agora) for s in seletivas]


@rotas.get("/{id_seletiva}", responses={404: ERROS[404]}, summary="Detalhar seletiva")
def detalhar(id_seletiva: int, servicos: ServicosDep, estado: EstadoDep) -> SeletivaSaida:
    """Detalhes de uma seletiva. Pública: não exige login."""
    return SeletivaSaida.de(servicos.seletivas.obter(id_seletiva), estado.relogio())


# ------------------------------------------------------------------- técnico


@rotas.post(
    "",
    status_code=status.HTTP_201_CREATED,
    responses={403: ERROS[403], 409: ERROS[409]},
    summary="Criar seletiva",
)
def criar(
    dados: SeletivaEntrada, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaSaida:
    """Técnico aprovado: cria uma seletiva do esporte marcado no seu perfil."""
    seletiva = servicos.seletivas.criar(usuario.email, DadosSeletiva(**dados.model_dump()))
    return SeletivaSaida.de(seletiva, estado.relogio())


@rotas.patch("/{id_seletiva}", responses=ERROS, summary="Editar seletiva")
def editar(
    id_seletiva: int,
    dados: SeletivaAtualizacao,
    usuario: UsuarioDep,
    servicos: ServicosDep,
    estado: EstadoDep,
) -> SeletivaSaida:
    """Técnico dono: altera uma seletiva futura.

    Aumentar o limite promove atletas da lista de espera. Mudar data ou local avisa
    os inscritos por e-mail.
    """
    alteracao = AlteracaoSeletiva(**dados.model_dump(exclude_unset=True))
    resultado = servicos.seletivas.editar(usuario.email, id_seletiva, alteracao)
    return SeletivaSaida.de(resultado.seletiva, estado.relogio())


@rotas.post("/{id_seletiva}/cancelamento", responses=ERROS, summary="Cancelar seletiva")
def cancelar(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaSaida:
    """Técnico dono: cancela a seletiva e avisa todos os inscritos por e-mail."""
    resultado = servicos.seletivas.cancelar_seletiva(usuario.email, id_seletiva)
    return SeletivaSaida.de(resultado.seletiva, estado.relogio())


@rotas.get("/{id_seletiva}/inscricoes", responses=ERROS, summary="Listar inscrições")
def listar_inscricoes(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep
) -> list[InscricaoTecnicoSaida]:
    """Técnico dono: confirmadas e lista de espera, com o perfil de cada atleta."""
    seletiva = servicos.seletivas.obter(id_seletiva)
    return [
        InscricaoTecnicoSaida.de(seletiva, inscricao, atleta)
        for inscricao, atleta in servicos.seletivas.inscricoes_detalhadas(
            usuario.email, id_seletiva
        )
    ]


@rotas.get(
    "/{id_seletiva}/inscricoes.csv",
    responses={**ERROS, 200: {"content": {"text/csv": {}}, "description": "Planilha CSV"}},
    response_class=Response,
    summary="Exportar inscrições (CSV)",
)
def exportar_inscricoes(id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep) -> Response:
    """Técnico dono: planilha com inscrições, perfis e avaliações (abre no Excel)."""
    itens = servicos.seletivas.inscricoes_detalhadas(usuario.email, id_seletiva)
    seletiva = servicos.seletivas.obter(id_seletiva)

    saida = io.StringIO()
    planilha = csv.writer(saida, delimiter=";")
    planilha.writerow(
        [
            "Situação",
            "Posição na espera",
            "Nome",
            "E-mail",
            "Modalidade",
            "Curso",
            "Período",
            "Posição",
            "Altura (cm)",
            "Inscrição em",
            "Resultado",
            "Média",
            *seletiva.criterios,
            "Observação",
        ]
    )
    for inscricao, atleta in itens:
        inscrita_em = para_local(inscricao.criada_em) if inscricao.criada_em else None
        planilha.writerow(
            [
                "Confirmada" if inscricao.confirmada else "Lista de espera",
                seletiva.posicao_na_espera(atleta.email) or "",
                atleta.nome,
                atleta.email,
                atleta.modalidade,
                atleta.curso,
                atleta.periodo or "",
                atleta.posicao,
                atleta.altura_cm or "",
                inscrita_em.strftime("%d/%m/%Y %H:%M") if inscrita_em else "",
                inscricao.resultado or "",
                _numero(inscricao.media),
                *(_numero(inscricao.notas.get(c)) for c in seletiva.criterios),
                inscricao.observacao,
            ]
        )
    # O BOM faz o Excel reconhecer os acentos (UTF-8).
    return Response(
        content="\ufeff" + saida.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="seletiva-{id_seletiva}.csv"'},
    )


def _numero(valor: float | None) -> str:
    return "" if valor is None else f"{valor:g}".replace(".", ",")


# ------------------------------------------------------------------ avaliação


@rotas.put(
    "/{id_seletiva}/inscricoes/{id_inscricao}/avaliacao",
    responses=ERROS,
    summary="Avaliar atleta",
)
def avaliar(
    id_seletiva: int,
    id_inscricao: int,
    dados: AvaliacaoEntrada,
    usuario: UsuarioDep,
    servicos: ServicosDep,
) -> AvaliacaoSaida:
    """Técnico dono, a partir do horário da seletiva: registra presença, notas e resultado.

    Pode ser refeita quantas vezes quiser até o resultado ser publicado.
    """
    inscricao = servicos.seletivas.avaliar(
        usuario.email, id_seletiva, id_inscricao, dados.resultado, dados.notas, dados.observacao
    )
    return AvaliacaoSaida.de(inscricao)


@rotas.get("/{id_seletiva}/ranking", responses=ERROS, summary="Ranking da seletiva")
def ranking(id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep) -> list[PosicaoRanking]:
    """Técnico dono: confirmados por média, do maior para o menor."""
    return [
        PosicaoRanking(posicao=posicao, **AvaliacaoSaida.de(inscricao).model_dump())
        for posicao, inscricao in enumerate(
            servicos.seletivas.ranking(usuario.email, id_seletiva), start=1
        )
    ]


@rotas.post("/{id_seletiva}/resultado", responses=ERROS, summary="Publicar resultado")
def publicar_resultado(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaSaida:
    """Técnico dono: finaliza a seletiva e envia o resultado a cada atleta por e-mail.

    Todos os confirmados precisam estar avaliados.
    """
    resultado = servicos.seletivas.publicar_resultado(usuario.email, id_seletiva)
    return SeletivaSaida.de(resultado.seletiva, estado.relogio())


# --------------------------------------------------------------------- atleta


@rotas.post(
    "/{id_seletiva}/inscricao",
    status_code=status.HTTP_201_CREATED,
    responses=ERROS,
    summary="Inscrever-se",
)
def inscrever(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaAtletaSaida:
    """Atleta: inscreve-se. Se a seletiva estiver lotada, entra na lista de espera."""
    resultado = servicos.seletivas.inscrever(usuario.email, id_seletiva)
    return SeletivaAtletaSaida.para_atleta(resultado.seletiva, estado.relogio(), usuario.email)


@rotas.delete("/{id_seletiva}/inscricao", responses=ERROS, summary="Cancelar inscrição")
def cancelar_inscricao(
    id_seletiva: int, usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> SeletivaAtletaSaida:
    """Atleta: cancela a inscrição. O primeiro da lista de espera assume a vaga."""
    resultado = servicos.seletivas.cancelar_inscricao(usuario.email, id_seletiva)
    return SeletivaAtletaSaida.para_atleta(resultado.seletiva, estado.relogio(), usuario.email)
