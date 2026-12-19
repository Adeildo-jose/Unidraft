"""Cadastro, login e gerenciamento da conta do usuário."""

from __future__ import annotations

from unidraft.erros import ErroAutenticacao, ErroNaoEncontrado, ErroRegraNegocio, ErroValidacao
from unidraft.esportes import esporte_valido
from unidraft.modelos import Funcao, Modalidade, Usuario
from unidraft.repositorios import RepositorioUsuarios
from unidraft.seguranca import HasherSenha
from unidraft.servicos.seletivas import ServicoSeletivas
from unidraft.validacao import normalizar_email, validar_email, validar_nome, validar_senha


class ServicoContas:
    def __init__(
        self,
        usuarios: RepositorioUsuarios,
        seletivas: ServicoSeletivas,
        hasher: HasherSenha,
    ) -> None:
        self._usuarios = usuarios
        self._seletivas = seletivas
        self._hasher = hasher

    def cadastrar(
        self, nome: str, email: str, senha: str, modalidade: Modalidade, funcao: Funcao
    ) -> Usuario:
        nome = validar_nome(nome)
        email = validar_email(email)
        validar_senha(senha)
        if self._usuarios.existe(email):
            raise ErroRegraNegocio("Este e-mail já está cadastrado.")

        usuario = Usuario(
            nome=nome,
            email=email,
            senha_hash=self._hasher.gerar_hash(senha),
            modalidade=modalidade,
            funcao=funcao,
        )
        self._usuarios.salvar(usuario)
        return usuario

    def email_disponivel(self, email: str) -> bool:
        return not self._usuarios.existe(email)

    def autenticar(self, email: str, senha: str) -> Usuario:
        usuario = self._usuarios.obter(email)
        # A mensagem é a mesma nos dois casos para não revelar quais e-mails existem.
        if not self._hasher.verificar(senha, usuario.senha_hash if usuario else None):
            raise ErroAutenticacao("E-mail ou senha incorretos.")
        assert usuario is not None
        return usuario

    def obter(self, email: str) -> Usuario:
        usuario = self._usuarios.obter(email)
        if usuario is None:
            raise ErroNaoEncontrado("Usuário não encontrado.")
        return usuario

    def obter_por_id(self, id_usuario: int) -> Usuario:
        usuario = self._usuarios.obter_por_id(id_usuario)
        if usuario is None:
            raise ErroNaoEncontrado("Usuário não encontrado.")
        return usuario

    def atualizar_nome(self, email: str, nome: str) -> Usuario:
        usuario = self.obter(email)
        usuario.nome = validar_nome(nome)
        self._usuarios.salvar(usuario)
        return usuario

    def atualizar_modalidade(self, email: str, modalidade: Modalidade) -> Usuario:
        usuario = self.obter(email)
        usuario.modalidade = modalidade
        self._usuarios.salvar(usuario)
        return usuario

    def definir_esporte(self, email: str, esporte: str) -> Usuario:
        if not esporte_valido(esporte):
            raise ErroValidacao(f"Esporte desconhecido: {esporte}.")
        usuario = self.obter(email)
        usuario.esporte = esporte
        self._usuarios.salvar(usuario)
        return usuario

    def alterar_senha(self, email: str, senha_atual: str, nova_senha: str) -> None:
        usuario = self._confirmar_senha(email, senha_atual)
        validar_senha(nova_senha)
        usuario.senha_hash = self._hasher.gerar_hash(nova_senha)
        self._usuarios.salvar(usuario)

    def excluir_conta(self, email: str, senha: str) -> None:
        usuario = self._confirmar_senha(email, senha)
        self._seletivas.remover_participacao(usuario)
        self._usuarios.remover(usuario.email)

    def _confirmar_senha(self, email: str, senha: str) -> Usuario:
        usuario = self.obter(normalizar_email(email))
        if not self._hasher.verificar(senha, usuario.senha_hash):
            raise ErroAutenticacao("Senha incorreta.")
        return usuario
