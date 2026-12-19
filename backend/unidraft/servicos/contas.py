"""Cadastro, login, confirmação de e-mail, recuperação de senha e perfil."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

from unidraft import mensagens
from unidraft.erros import (
    ErroAutenticacao,
    ErroNaoEncontrado,
    ErroPermissao,
    ErroRegraNegocio,
    ErroValidacao,
)
from unidraft.esportes import esporte_valido
from unidraft.modelos import Funcao, Modalidade, StatusConta, Usuario
from unidraft.notificacoes import Notificador
from unidraft.repositorios import RepositorioUsuarios
from unidraft.seguranca import HasherSenha
from unidraft.servicos.seletivas import ServicoSeletivas
from unidraft.tokens import Finalidade, GerenciadorTokens
from unidraft.validacao import (
    normalizar_email,
    validar_altura,
    validar_email,
    validar_nome,
    validar_periodo,
    validar_senha,
    validar_texto,
)

VALIDADE_CONFIRMACAO = timedelta(hours=48)
VALIDADE_REDEFINICAO = timedelta(minutes=30)
CAMPOS_PERFIL = (
    "nome",
    "modalidade",
    "esporte",
    "curso",
    "periodo",
    "posicao",
    "altura_cm",
    "experiencia",
)


@dataclass(frozen=True)
class OpcoesContas:
    url_frontend: str = "http://localhost:5173"
    exigir_confirmacao_email: bool = False
    validade_acesso: timedelta = timedelta(minutes=60)


class ServicoContas:
    def __init__(
        self,
        usuarios: RepositorioUsuarios,
        seletivas: ServicoSeletivas,
        hasher: HasherSenha,
        tokens: GerenciadorTokens,
        notificador: Notificador,
        opcoes: OpcoesContas | None = None,
    ) -> None:
        self._usuarios = usuarios
        self._seletivas = seletivas
        self._hasher = hasher
        self._tokens = tokens
        self._notificador = notificador
        self.opcoes = opcoes or OpcoesContas()

    # ---------------------------------------------------------------- cadastro

    def cadastrar(
        self, nome: str, email: str, senha: str, modalidade: Modalidade, funcao: Funcao
    ) -> Usuario:
        """Cria a conta. Técnicos ficam pendentes até a coordenação aprovar."""
        if funcao is Funcao.COORDENACAO:
            raise ErroPermissao("Contas da coordenação são criadas pelo administrador do sistema.")
        usuario = self._novo_usuario(nome, email, senha, modalidade, funcao)
        if funcao is Funcao.TECNICO:
            usuario.status = StatusConta.PENDENTE
        usuario.email_confirmado = not self.opcoes.exigir_confirmacao_email
        self._usuarios.salvar(usuario)
        if not usuario.email_confirmado:
            self._enviar_confirmacao(usuario)
        return usuario

    def criar_coordenacao(self, nome: str, email: str, senha: str) -> Usuario:
        """Conta da coordenação de esportes (criada pela linha de comando)."""
        usuario = self._novo_usuario(nome, email, senha, Modalidade.MASCULINO, Funcao.COORDENACAO)
        return self._usuarios.salvar(usuario)

    def email_disponivel(self, email: str) -> bool:
        return not self._usuarios.existe(email)

    def _novo_usuario(
        self, nome: str, email: str, senha: str, modalidade: Modalidade, funcao: Funcao
    ) -> Usuario:
        nome = validar_nome(nome)
        email = validar_email(email)
        validar_senha(senha)
        if self._usuarios.existe(email):
            raise ErroRegraNegocio("Este e-mail já está cadastrado.")
        return Usuario(
            nome=nome,
            email=email,
            senha_hash=self._hasher.gerar_hash(senha),
            modalidade=modalidade,
            funcao=funcao,
        )

    # ------------------------------------------------------------ login/sessão

    def autenticar(self, email: str, senha: str) -> Usuario:
        usuario = self._usuarios.obter(email)
        # A mensagem é a mesma nos dois casos para não revelar quais e-mails existem.
        if not self._hasher.verificar(senha, usuario.senha_hash if usuario else None):
            raise ErroAutenticacao("E-mail ou senha incorretos.")
        assert usuario is not None
        if not usuario.email_confirmado:
            raise ErroPermissao(
                f"Confirme seu e-mail antes de entrar: enviamos um link para {usuario.email}."
            )
        return usuario

    def emitir_acesso(self, usuario: Usuario) -> str:
        return self._tokens.criar(usuario, Finalidade.ACESSO, self.opcoes.validade_acesso)

    def usuario_da_sessao(self, token: str) -> Usuario:
        """Usuário dono do token de acesso. Trocar a senha encerra as sessões antigas."""
        lido = self._tokens.ler(token, Finalidade.ACESSO)
        usuario = self._usuarios.obter_por_id(lido.id_usuario)
        if usuario is None or not lido.pertence_a(usuario):
            raise ErroAutenticacao("Sessão inválida ou expirada. Faça login novamente.")
        return usuario

    # ------------------------------------------------------ confirmação de e-mail

    def confirmar_email(self, token: str) -> Usuario:
        lido = self._tokens.ler(token, Finalidade.CONFIRMAR_EMAIL)
        usuario = self._usuarios.obter_por_id(lido.id_usuario)
        if usuario is None or not lido.pertence_a(usuario):
            raise ErroAutenticacao("Link de confirmação inválido ou expirado.")
        usuario.email_confirmado = True
        return self._usuarios.salvar(usuario)

    def reenviar_confirmacao(self, email: str) -> None:
        """Não informa se o e-mail existe, para não revelar quem tem conta."""
        usuario = self._usuarios.obter(email)
        if usuario is not None and not usuario.email_confirmado:
            self._enviar_confirmacao(usuario)

    def _enviar_confirmacao(self, usuario: Usuario) -> None:
        token = self._tokens.criar(usuario, Finalidade.CONFIRMAR_EMAIL, VALIDADE_CONFIRMACAO)
        link = self._link("/confirmar-email", token)
        self._notificador.enviar([usuario.email], *mensagens.confirmar_email(usuario, link))

    # ----------------------------------------------------- recuperação de senha

    def solicitar_redefinicao_senha(self, email: str) -> None:
        """Envia o link de redefinição. Não informa se o e-mail existe."""
        usuario = self._usuarios.obter(email)
        if usuario is None:
            return
        token = self._tokens.criar(usuario, Finalidade.REDEFINIR_SENHA, VALIDADE_REDEFINICAO)
        link = self._link("/redefinir-senha", token)
        self._notificador.enviar([usuario.email], *mensagens.redefinir_senha(usuario, link))

    def redefinir_senha(self, token: str, nova_senha: str) -> None:
        lido = self._tokens.ler(token, Finalidade.REDEFINIR_SENHA)
        usuario = self._usuarios.obter_por_id(lido.id_usuario)
        # pertence_a falha se a senha já mudou: o link só vale uma vez.
        if usuario is None or not lido.pertence_a(usuario):
            raise ErroAutenticacao("Link de redefinição inválido, expirado ou já usado.")
        validar_senha(nova_senha)
        usuario.senha_hash = self._hasher.gerar_hash(nova_senha)
        # Quem recebeu o link provou ser dono do e-mail.
        usuario.email_confirmado = True
        self._usuarios.salvar(usuario)

    def _link(self, caminho: str, token: str) -> str:
        return f"{self.opcoes.url_frontend.rstrip('/')}{caminho}?{urlencode({'token': token})}"

    # ------------------------------------------------------------------ perfil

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

    def atualizar_perfil(self, email: str, campos: dict[str, Any]) -> Usuario:
        """Atualiza os campos informados. A função (atleta/técnico) não pode mudar."""
        desconhecidos = set(campos) - set(CAMPOS_PERFIL)
        if desconhecidos:
            raise ErroValidacao(
                f"Campo que não pode ser alterado: {', '.join(sorted(desconhecidos))}."
            )
        usuario = self.obter(email)
        for campo, valor in campos.items():
            setattr(usuario, campo, self._validar_campo_perfil(campo, valor))
        return self._usuarios.salvar(usuario)

    def definir_esporte(self, email: str, esporte: str) -> Usuario:
        return self.atualizar_perfil(email, {"esporte": esporte})

    @staticmethod
    def _validar_campo_perfil(campo: str, valor: Any) -> Any:
        if campo in ("periodo", "altura_cm"):
            if valor is None:
                return None
            return validar_periodo(valor) if campo == "periodo" else validar_altura(valor)
        if valor is None:
            raise ErroValidacao(f"O campo {campo} não pode ficar vazio.")
        if campo == "nome":
            return validar_nome(valor)
        if campo == "modalidade":
            return Modalidade(valor)
        if campo == "esporte":
            if valor and not esporte_valido(valor):
                raise ErroValidacao(f"Esporte desconhecido: {valor}.")
            return valor
        limites = {"curso": 100, "posicao": 60, "experiencia": 1000}
        return validar_texto(valor, f"O campo {campo}", 0, limites[campo])

    # ----------------------------------------------------------------- senha/conta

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
