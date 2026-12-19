"""Comandos de administração do Unidraft.

    python -m unidraft migrar              # aplica as migrações do banco
    python -m unidraft criar-coordenacao   # cria uma conta da coordenação de esportes
    python -m unidraft enviar-lembretes    # e-mails de véspera (para agendar no cron)
    python -m unidraft exportar-openapi    # contrato da API, usado para gerar os tipos do frontend

O uso do sistema em si (atletas e técnicos) é pela API e pelo site.
"""

from __future__ import annotations

import argparse
import getpass
import json
import os
import secrets
import sys
from collections.abc import Callable, Sequence
from dataclasses import replace
from pathlib import Path

from unidraft.aplicacao import Servicos, montar_servicos
from unidraft.config import Config, carregar_config
from unidraft.db.conexao import aplicar_migracoes, criar_engine, criar_fabrica_sessoes
from unidraft.erros import ErroUnidraft
from unidraft.notificacoes import criar_notificador
from unidraft.seguranca import HasherSenha
from unidraft.tokens import GerenciadorTokens


def executar_com_servicos(config: Config, acao: Callable[[Servicos], object]) -> object:
    """Roda a ação numa transação: confirma se der certo, desfaz se der erro."""
    engine = criar_engine(config.database_url)
    try:
        with criar_fabrica_sessoes(engine)() as sessao, sessao.begin():
            servicos = montar_servicos(
                sessao,
                criar_notificador(config),
                HasherSenha(),
                GerenciadorTokens(config.jwt_segredo or secrets.token_urlsafe(32)),
            )
            return acao(servicos)
    finally:
        engine.dispose()


def migrar(config: Config, _args: argparse.Namespace) -> int:
    aplicar_migracoes(config.database_url)
    print("Banco de dados atualizado.")
    return 0


def criar_coordenacao(config: Config, args: argparse.Namespace) -> int:
    senha = os.getenv("UNIDRAFT_SENHA_COORDENACAO")
    if not senha:
        senha = getpass.getpass("Senha: ")
        if getpass.getpass("Repita a senha: ") != senha:
            print("As senhas não conferem.", file=sys.stderr)
            return 1
    usuario = executar_com_servicos(
        config, lambda s: s.contas.criar_coordenacao(args.nome, args.email, senha)
    )
    print(f"Conta da coordenação criada: {usuario.email}")
    return 0


def enviar_lembretes(config: Config, _args: argparse.Namespace) -> int:
    enviados = executar_com_servicos(config, lambda s: s.seletivas.enviar_lembretes())
    print(f"Lembretes enviados para {enviados} seletiva(s).")
    return 0


def exportar_openapi(config: Config, args: argparse.Namespace) -> int:
    # Importado aqui para os outros comandos não carregarem o FastAPI à toa.
    from unidraft.api.app import criar_app

    # Banco em memória e segredo descartável: o contrato não depende de nenhum dos dois.
    engine = criar_engine("sqlite://")
    try:
        app = criar_app(replace(config, jwt_segredo="exportacao"), engine=engine)
        contrato = json.dumps(app.openapi(), ensure_ascii=False, indent=2) + "\n"
    finally:
        engine.dispose()
    args.arquivo.write_text(contrato, encoding="utf-8")
    print(f"Contrato da API salvo em {args.arquivo}.")
    return 0


def criar_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="python -m unidraft", description=__doc__.splitlines()[0])
    comandos = parser.add_subparsers(dest="comando", required=True, metavar="comando")

    comandos.add_parser("migrar", help="aplica as migrações do banco").set_defaults(funcao=migrar)

    coordenacao = comandos.add_parser(
        "criar-coordenacao",
        help="cria uma conta da coordenação de esportes",
        description="A senha é pedida no terminal ou lida de UNIDRAFT_SENHA_COORDENACAO.",
    )
    coordenacao.add_argument("--nome", required=True)
    coordenacao.add_argument("--email", required=True, help="e-mail @ufrpe.br")
    coordenacao.set_defaults(funcao=criar_coordenacao)

    comandos.add_parser(
        "enviar-lembretes",
        help="envia o lembrete das seletivas das próximas 24 horas",
        description="Cada seletiva recebe um único lembrete. Agende a cada hora (cron).",
    ).set_defaults(funcao=enviar_lembretes)

    openapi = comandos.add_parser(
        "exportar-openapi",
        help="salva o contrato OpenAPI da API",
        description="Depois, no frontend, `npm run tipos` gera os tipos TypeScript a partir dele.",
    )
    openapi.add_argument(
        "arquivo",
        nargs="?",
        type=Path,
        default=Path("../frontend/openapi.json"),
        help="destino (padrão: ../frontend/openapi.json)",
    )
    openapi.set_defaults(funcao=exportar_openapi)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = criar_parser().parse_args(argv)
    try:
        return args.funcao(carregar_config(), args)
    except ErroUnidraft as erro:
        print(f"Erro: {erro}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
