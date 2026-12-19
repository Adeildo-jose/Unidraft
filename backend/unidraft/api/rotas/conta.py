"""Rotas do usuário logado (/me): perfil, senha, exclusão e seletivas dele."""

from fastapi import APIRouter, status

from unidraft.api.dependencias import EstadoDep, ServicosDep, UsuarioDep
from unidraft.api.esquemas import (
    AlterarSenhaEntrada,
    AtualizarPerfilEntrada,
    ConfirmarSenhaEntrada,
    SeletivaAtletaSaida,
    SeletivaSaida,
    UsuarioSaida,
)
from unidraft.erros import ErroPermissao

rotas = APIRouter(prefix="/me", tags=["Minha conta"])


@rotas.get("", summary="Ver meu perfil")
def ver_perfil(usuario: UsuarioDep) -> UsuarioSaida:
    return UsuarioSaida.de(usuario)


@rotas.patch("", summary="Atualizar meu perfil")
def atualizar_perfil(
    dados: AtualizarPerfilEntrada, usuario: UsuarioDep, servicos: ServicosDep
) -> UsuarioSaida:
    """Atualiza os campos enviados. Para limpar período ou altura, envie `null`."""
    campos = dados.model_dump(exclude_unset=True)
    return UsuarioSaida.de(servicos.contas.atualizar_perfil(usuario.email, campos))


@rotas.put("/senha", status_code=status.HTTP_204_NO_CONTENT, summary="Alterar senha")
def alterar_senha(dados: AlterarSenhaEntrada, usuario: UsuarioDep, servicos: ServicosDep) -> None:
    """Troca a senha (exige a atual). As outras sessões abertas são encerradas."""
    servicos.contas.alterar_senha(usuario.email, dados.senha_atual, dados.nova_senha)


@rotas.post("/exclusao", status_code=status.HTTP_204_NO_CONTENT, summary="Excluir minha conta")
def excluir_conta(dados: ConfirmarSenhaEntrada, usuario: UsuarioDep, servicos: ServicosDep) -> None:
    """Exclui a conta (exige a senha).

    Atleta: sai das seletivas futuras, e o primeiro da lista de espera assume a vaga.
    Técnico: as seletivas futuras dele são canceladas e os inscritos são avisados.
    """
    servicos.contas.excluir_conta(usuario.email, dados.senha)


@rotas.get("/seletivas", summary="Minhas seletivas (técnico)")
def minhas_seletivas(
    usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> list[SeletivaSaida]:
    """Todas as seletivas que o técnico criou, inclusive finalizadas e canceladas."""
    if not usuario.eh_tecnico:
        raise ErroPermissao("Apenas técnicos têm seletivas próprias.")
    agora = estado.relogio()
    return [SeletivaSaida.de(s, agora) for s in servicos.seletivas.listar_do_tecnico(usuario.email)]


@rotas.get("/inscricoes", summary="Minhas inscrições (atleta)")
def minhas_inscricoes(
    usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> list[SeletivaAtletaSaida]:
    """Todas as seletivas em que o atleta se inscreveu, com status e resultado publicado."""
    agora = estado.relogio()
    return [
        SeletivaAtletaSaida.para_atleta(s, agora, usuario.email)
        for s in servicos.seletivas.listar_inscricoes(usuario.email)
    ]


@rotas.get("/seletivas-disponiveis", summary="Seletivas para mim (atleta)")
def seletivas_disponiveis(
    usuario: UsuarioDep, servicos: ServicosDep, estado: EstadoDep
) -> list[SeletivaAtletaSaida]:
    """Seletivas futuras do esporte e da modalidade do atleta."""
    agora = estado.relogio()
    return [
        SeletivaAtletaSaida.para_atleta(s, agora, usuario.email)
        for s in servicos.seletivas.listar_disponiveis(usuario.email)
    ]
