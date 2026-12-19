"""Persistência em arquivos JSON.

Os serviços só conhecem os métodos públicos destes repositórios. Na Fase 1 eles
serão trocados por repositórios SQLAlchemy com os mesmos métodos.
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

from unidraft.modelos import Seletiva, Usuario
from unidraft.validacao import normalizar_email


class ArquivoJson:
    """Lê e grava uma lista de objetos em um arquivo JSON."""

    def __init__(self, caminho: Path) -> None:
        self.caminho = caminho

    def ler(self) -> list[dict[str, Any]]:
        if not self.caminho.exists() or self.caminho.stat().st_size == 0:
            return []
        with self.caminho.open(encoding="utf-8") as arquivo:
            return json.load(arquivo)

    def gravar(self, dados: list[dict[str, Any]]) -> None:
        """Grava em um arquivo temporário e o troca pelo original de uma vez.

        Assim uma falha no meio da gravação nunca deixa o arquivo corrompido.
        """
        self.caminho.parent.mkdir(parents=True, exist_ok=True)
        descritor, temporario = tempfile.mkstemp(
            dir=self.caminho.parent, prefix=f".{self.caminho.name}.", suffix=".tmp"
        )
        try:
            with os.fdopen(descritor, "w", encoding="utf-8") as arquivo:
                json.dump(dados, arquivo, indent=4, ensure_ascii=False)
            os.replace(temporario, self.caminho)
        except BaseException:
            Path(temporario).unlink(missing_ok=True)
            raise


class RepositorioUsuarios:
    def __init__(self, caminho: Path) -> None:
        self._arquivo = ArquivoJson(caminho)

    def listar(self) -> list[Usuario]:
        return [Usuario.from_dict(dados) for dados in self._arquivo.ler()]

    def obter(self, email: str) -> Usuario | None:
        email = normalizar_email(email)
        return next((u for u in self.listar() if u.email == email), None)

    def existe(self, email: str) -> bool:
        return self.obter(email) is not None

    def salvar(self, usuario: Usuario) -> None:
        """Insere o usuário ou atualiza o registro com o mesmo e-mail."""
        usuarios = [u for u in self.listar() if u.email != usuario.email]
        usuarios.append(usuario)
        self._arquivo.gravar([u.to_dict() for u in usuarios])

    def remover(self, email: str) -> None:
        email = normalizar_email(email)
        self._arquivo.gravar([u.to_dict() for u in self.listar() if u.email != email])


class RepositorioSeletivas:
    def __init__(self, caminho: Path) -> None:
        self._arquivo = ArquivoJson(caminho)

    def listar(self) -> list[Seletiva]:
        return [Seletiva.from_dict(dados) for dados in self._arquivo.ler()]

    def obter(self, id_seletiva: int) -> Seletiva | None:
        return next((s for s in self.listar() if s.id == id_seletiva), None)

    def proximo_id(self) -> int:
        # Seletivas nunca são apagadas (só canceladas), então o maior ID nunca
        # some e um ID nunca é reaproveitado.
        return max((s.id for s in self.listar()), default=0) + 1

    def salvar(self, seletiva: Seletiva) -> None:
        seletivas = [s for s in self.listar() if s.id != seletiva.id]
        seletivas.append(seletiva)
        seletivas.sort(key=lambda s: s.id)
        self._arquivo.gravar([s.to_dict() for s in seletivas])
