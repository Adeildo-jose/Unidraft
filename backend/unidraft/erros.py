"""Exceções de domínio.

Cada tipo corresponde a uma categoria de falha. A interface de linha de comando
mostra a mensagem ao usuário; na API (Fase 1) cada tipo vira um status HTTP.
"""


class ErroUnidraft(Exception):
    """Base de todos os erros esperados do sistema."""


class ErroValidacao(ErroUnidraft):
    """Dado de entrada em formato inválido (HTTP 422)."""


class ErroAutenticacao(ErroUnidraft):
    """Credenciais incorretas (HTTP 401)."""


class ErroPermissao(ErroUnidraft):
    """O usuário não pode realizar a ação (HTTP 403)."""


class ErroNaoEncontrado(ErroUnidraft):
    """Recurso inexistente (HTTP 404)."""


class ErroRegraNegocio(ErroUnidraft):
    """A ação viola uma regra do negócio, ex.: seletiva lotada (HTTP 409)."""
