"""Armazenamento seguro de senhas com bcrypt."""

import bcrypt


class HasherSenha:
    """Gera e confere hashes bcrypt. O custo (rounds) é configurável para os testes."""

    def __init__(self, rounds: int = 12) -> None:
        self.rounds = rounds
        # Hash usado quando o usuário não existe: o login leva o mesmo tempo nos
        # dois casos e não revela quais e-mails estão cadastrados.
        self._hash_falso = self.gerar_hash("senha-inexistente")

    def gerar_hash(self, senha: str) -> str:
        salt = bcrypt.gensalt(rounds=self.rounds)
        return bcrypt.hashpw(senha.encode("utf-8"), salt).decode("ascii")

    def verificar(self, senha: str, senha_hash: str | None) -> bool:
        alvo = senha_hash or self._hash_falso
        try:
            correta = bcrypt.checkpw(senha.encode("utf-8"), alvo.encode("ascii"))
        except ValueError:
            return False
        return correta and senha_hash is not None
