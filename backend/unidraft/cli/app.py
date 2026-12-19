"""Menus da interface de linha de comando.

Esta camada só cuida de perguntar e mostrar: toda regra de negócio fica nos
serviços (unidraft.servicos).
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from functools import partial
from typing import TypeVar

from sqlalchemy.orm import Session

from unidraft.aplicacao import montar_servicos
from unidraft.cli import tela
from unidraft.config import carregar_config
from unidraft.db.conexao import aplicar_migracoes, criar_engine, criar_fabrica_sessoes
from unidraft.erros import ErroUnidraft, ErroValidacao
from unidraft.esportes import ESPORTES_COLETIVOS, ESPORTES_INDIVIDUAIS
from unidraft.modelos import Funcao, Modalidade, ModalidadeSeletiva, Seletiva, Usuario
from unidraft.notificacoes import criar_notificador
from unidraft.seguranca import HasherSenha
from unidraft.servicos import Resultado, ServicoContas, ServicoSeletivas
from unidraft.validacao import validar_data_hora, validar_email, validar_nome, validar_senha

T = TypeVar("T")

MODALIDADES = [(m.value, m) for m in Modalidade]
MODALIDADES_SELETIVA = [(m.value, m) for m in ModalidadeSeletiva]
FUNCOES = [(f.value, f) for f in Funcao]


class Aplicacao:
    """Serviços usados pela CLI, ligados a uma sessão do banco."""

    def __init__(
        self,
        sessao: Session,
        contas: ServicoContas,
        seletivas: ServicoSeletivas,
        email_habilitado: bool,
    ) -> None:
        self.sessao = sessao
        self.contas = contas
        self.seletivas = seletivas
        self.email_habilitado = email_habilitado

    def executar(self, acao: Callable[[], T]) -> T | None:
        """Executa uma ação e grava no banco; se ela for recusada, desfaz e avisa."""
        try:
            resultado = acao()
            self.sessao.commit()
        except ErroUnidraft as erro:
            self.sessao.rollback()
            tela.aviso(f"✗ {erro}", espera=2.0)
            return None
        except BaseException:
            self.sessao.rollback()
            raise
        return resultado

    def tentar(self, acao: Callable[[], object]) -> bool:
        """Como executar(), para ações sem retorno: devolve se deu certo."""
        return self.executar(lambda: acao() or True) is not None


def aviso_email(resultado: Resultado, mensagem: str, email_habilitado: bool) -> None:
    if not email_habilitado:
        complemento = ""
    elif resultado.notificacao_enviada:
        complemento = "\nNotificação enviada por e-mail."
    else:
        complemento = "\nNão foi possível enviar a notificação por e-mail."
    tela.aviso(f"✓ {mensagem}{complemento}", espera=2.0)


def mostrar_seletiva(seletiva: Seletiva) -> None:
    print(
        f"\n#{seletiva.id} | {seletiva.esporte} ({seletiva.modalidade}) | {seletiva.data_formatada()}"
    )
    print(f"   Vagas: {len(seletiva.inscritos)}/{seletiva.limite} preenchidas")


class Cli:
    def __init__(self, app: Aplicacao) -> None:
        self.app = app

    def executar(self) -> None:
        while True:
            tela.titulo("Bem-vindo ao Unidraft!")
            acao = tela.escolher(
                [("Fazer cadastro", self.cadastro), ("Fazer login", self.login)],
                rotulo_voltar="Sair",
            )
            if acao is None:
                print("\nSaindo do sistema. Até mais!")
                return
            acao()

    def cadastro(self) -> None:
        tela.titulo("FAÇA SEU CADASTRO  (digite 0 para cancelar)")
        nome = tela.ler_validado("Nome completo: ", validar_nome)
        if nome is None:
            return
        email = tela.ler_validado("E-mail institucional: ", self._validar_email_novo)
        if email is None:
            return
        print("A senha precisa de 8+ caracteres, maiúscula, minúscula, número e símbolo.")
        senha = tela.ler_validado("Senha: ", validar_senha, senha=True)
        if senha is None:
            return
        if tela.ler_senha("Confirme a senha: ") != senha:
            tela.aviso("✗ As senhas não conferem. Cadastro cancelado.")
            return
        print("\nModalidade:")
        modalidade = tela.escolher(MODALIDADES, rotulo_voltar="Cancelar")
        if modalidade is None:
            return
        print("\nFunção:")
        funcao = tela.escolher(FUNCOES, rotulo_voltar="Cancelar")
        if funcao is None:
            return

        usuario = self.app.executar(
            lambda: self.app.contas.cadastrar(nome, email, senha, modalidade, funcao)
        )
        if usuario:
            tela.aviso("✓ Cadastro realizado com sucesso! Agora faça o login.")

    def _validar_email_novo(self, texto: str) -> str:
        email = validar_email(texto)
        if not self.app.contas.email_disponivel(email):
            raise ErroValidacao("Este e-mail já está cadastrado.")
        return email

    def login(self) -> None:
        tela.titulo("FAÇA SEU LOGIN  (digite 0 para voltar)")
        email = input("E-mail: ").strip()
        if email == tela.VOLTAR:
            return
        senha = tela.ler_senha("Senha: ")
        usuario = self.app.executar(lambda: self.app.contas.autenticar(email, senha))
        if usuario:
            tela.aviso(f"✓ Bem-vindo(a), {usuario.nome}!", espera=1.0)
            MenuUsuario(self.app, usuario.email).executar()


class MenuUsuario:
    def __init__(self, app: Aplicacao, email: str) -> None:
        self.app = app
        self.email = email
        self.conta_excluida = False

    @property
    def usuario(self) -> Usuario:
        return self.app.contas.obter(self.email)

    def executar(self) -> None:
        while not self.conta_excluida:
            usuario = self.usuario
            tela.titulo(f"MENU — {usuario.nome} ({usuario.funcao})")
            acao = tela.escolher(
                [
                    ("Ver meu perfil", self.ver_perfil),
                    ("Marcar esporte", self.marcar_esporte),
                    ("Seletivas", self.seletivas),
                    ("Editar dados da conta", self.editar_dados),
                    ("Excluir conta", self.excluir_conta),
                ],
                rotulo_voltar="Sair da conta",
            )
            if acao is None:
                return
            acao()

    def ver_perfil(self) -> None:
        u = self.usuario
        tela.titulo("MEU PERFIL")
        print(f"\nNome:       {u.nome}")
        print(f"E-mail:     {u.email}")
        print(f"Função:     {u.funcao}")
        print(f"Modalidade: {u.modalidade}")
        print(f"Esporte:    {u.esporte or 'nenhum marcado'}")
        tela.pausar()

    def marcar_esporte(self) -> None:
        tela.titulo("MARCAR ESPORTE")
        grupo = tela.escolher(
            [
                ("Esportes individuais", ESPORTES_INDIVIDUAIS),
                ("Esportes coletivos", ESPORTES_COLETIVOS),
            ]
        )
        if grupo is None:
            return
        esporte = tela.escolher([(nome, nome) for nome in grupo])
        if esporte is None:
            return
        if self.app.executar(lambda: self.app.contas.definir_esporte(self.email, esporte)):
            tela.aviso(f"✓ Esporte marcado: {esporte}")

    def seletivas(self) -> None:
        if self.usuario.eh_tecnico:
            MenuTecnico(self.app, self.email).executar()
        else:
            MenuAtleta(self.app, self.email).executar()

    def editar_dados(self) -> None:
        tela.titulo("EDITAR DADOS DA CONTA")
        acao = tela.escolher(
            [
                ("Editar nome", self._editar_nome),
                ("Alterar senha", self._alterar_senha),
                ("Editar modalidade", self._editar_modalidade),
            ]
        )
        if acao is not None:
            acao()

    def _editar_nome(self) -> None:
        nome = tela.ler_validado("Novo nome (0 para cancelar): ", validar_nome)
        if nome and self.app.executar(lambda: self.app.contas.atualizar_nome(self.email, nome)):
            tela.aviso("✓ Nome atualizado!")

    def _alterar_senha(self) -> None:
        atual = tela.ler_senha("Senha atual: ")
        nova = tela.ler_validado("Nova senha (0 para cancelar): ", validar_senha, senha=True)
        if nova is None:
            return
        if tela.ler_senha("Confirme a nova senha: ") != nova:
            tela.aviso("✗ As senhas não conferem.")
            return
        if self.app.tentar(lambda: self.app.contas.alterar_senha(self.email, atual, nova)):
            tela.aviso("✓ Senha alterada!")

    def _editar_modalidade(self) -> None:
        modalidade = tela.escolher(MODALIDADES, rotulo_voltar="Cancelar")
        if modalidade and self.app.executar(
            lambda: self.app.contas.atualizar_modalidade(self.email, modalidade)
        ):
            tela.aviso("✓ Modalidade atualizada!")

    def excluir_conta(self) -> None:
        tela.titulo("EXCLUIR CONTA")
        print("\nSuas inscrições serão canceladas e, se você for técnico, suas seletivas")
        print("futuras também (os inscritos serão avisados). Esta ação não pode ser desfeita.\n")
        if not tela.confirmar("Tem certeza que deseja excluir sua conta?"):
            tela.aviso("Exclusão cancelada.")
            return
        senha = tela.ler_senha("Digite sua senha para confirmar: ")
        if not self.app.tentar(lambda: self.app.contas.excluir_conta(self.email, senha)):
            return
        self.conta_excluida = True
        tela.aviso("✓ Sua conta foi excluída.", espera=2.0)


class MenuTecnico:
    def __init__(self, app: Aplicacao, email: str) -> None:
        self.app = app
        self.email = email

    def executar(self) -> None:
        while True:
            tela.titulo("MENU DO TÉCNICO")
            acao = tela.escolher(
                [
                    ("Criar seletiva", self.criar),
                    ("Ver minhas seletivas e inscritos", self.ver_minhas),
                    ("Cancelar seletiva", self.cancelar),
                ]
            )
            if acao is None:
                return
            acao()

    def criar(self) -> None:
        esporte = self.app.contas.obter(self.email).esporte
        tela.titulo("CRIAR SELETIVA  (digite 0 para cancelar)")
        if not esporte:
            tela.aviso("✗ Marque um esporte no seu perfil antes de criar uma seletiva.", espera=2.0)
            return
        print(f"\nEsporte: {esporte}")
        data_hora = tela.ler_validado(
            "Data e horário (dd/mm/aaaa hh:mm): ",
            partial(validar_data_hora, agora=self.app.seletivas.agora()),
        )
        if data_hora is None:
            return
        limite = tela.ler_inteiro("Limite de participantes: ")
        if limite is None:
            return
        print("\nModalidade da seletiva:")
        modalidade = tela.escolher(MODALIDADES_SELETIVA, rotulo_voltar="Cancelar")
        if modalidade is None:
            return
        seletiva = self.app.executar(
            lambda: self.app.seletivas.criar(self.email, data_hora, limite, modalidade)
        )
        if seletiva:
            tela.aviso(
                f"✓ Seletiva #{seletiva.id} criada para {seletiva.data_formatada()}!", espera=2.0
            )

    def ver_minhas(self) -> None:
        tela.titulo("MINHAS SELETIVAS")
        seletivas = self.app.seletivas.listar_do_tecnico(self.email)
        if not seletivas:
            print("\nVocê ainda não criou nenhuma seletiva.")
        agora = self.app.seletivas.agora()
        for s in seletivas:
            mostrar_seletiva(s)
            situacao = (
                "cancelada" if s.cancelada else "encerrada" if s.ja_ocorreu(agora) else "aberta"
            )
            print(f"   Situação: {situacao}")
            if s.inscritos:
                print("   Inscritos:")
                for email in s.inscritos:
                    print(f"     - {email}")
            else:
                print("   Inscritos: nenhum até o momento.")
        tela.pausar()

    def cancelar(self) -> None:
        tela.titulo("CANCELAR SELETIVA")
        agora = self.app.seletivas.agora()
        ativas = [
            s for s in self.app.seletivas.listar_do_tecnico(self.email) if s.esta_ativa(agora)
        ]
        if not ativas:
            tela.aviso("Você não tem seletivas abertas.")
            return
        for s in ativas:
            mostrar_seletiva(s)
        print()
        id_seletiva = tela.ler_inteiro("ID da seletiva a cancelar (0 para voltar): ")
        if id_seletiva is None:
            return
        if not tela.confirmar(f"Tem certeza que deseja cancelar a seletiva #{id_seletiva}?"):
            tela.aviso("Cancelamento abortado.")
            return
        resultado = self.app.executar(
            lambda: self.app.seletivas.cancelar_seletiva(self.email, id_seletiva)
        )
        if resultado:
            aviso_email(resultado, f"Seletiva #{id_seletiva} cancelada.", self.app.email_habilitado)


class MenuAtleta:
    def __init__(self, app: Aplicacao, email: str) -> None:
        self.app = app
        self.email = email

    def executar(self) -> None:
        while True:
            tela.titulo("MENU DO ATLETA")
            acao = tela.escolher(
                [
                    ("Ver seletivas disponíveis", self.ver_disponiveis),
                    ("Inscrever-se em seletiva", self.inscrever),
                    ("Minhas inscrições", self.ver_inscricoes),
                    ("Cancelar inscrição", self.cancelar_inscricao),
                ]
            )
            if acao is None:
                return
            acao()

    def _listar_disponiveis(self) -> list[Seletiva] | None:
        disponiveis = self.app.executar(lambda: self.app.seletivas.listar_disponiveis(self.email))
        if disponiveis is None:
            return None
        if not disponiveis:
            tela.aviso(
                "Nenhuma seletiva disponível para o seu esporte e modalidade no momento.", 2.0
            )
            return None
        for s in disponiveis:
            mostrar_seletiva(s)
            if self.email in s.inscritos:
                print("   Situação: você está inscrito(a).")
            elif s.lotada:
                print("   Situação: lotada.")
            else:
                print(f"   Situação: {s.vagas_restantes} vaga(s) disponível(is).")
        return disponiveis

    def ver_disponiveis(self) -> None:
        tela.titulo("SELETIVAS DISPONÍVEIS")
        if self._listar_disponiveis():
            tela.pausar()

    def inscrever(self) -> None:
        tela.titulo("INSCREVER-SE EM SELETIVA")
        if not self._listar_disponiveis():
            return
        print()
        id_seletiva = tela.ler_inteiro("ID da seletiva (0 para voltar): ")
        if id_seletiva is None:
            return
        resultado = self.app.executar(lambda: self.app.seletivas.inscrever(self.email, id_seletiva))
        if resultado:
            aviso_email(
                resultado,
                f"Inscrição confirmada! Até {resultado.seletiva.data_formatada()}.",
                self.app.email_habilitado,
            )

    def ver_inscricoes(self) -> None:
        tela.titulo("MINHAS INSCRIÇÕES")
        inscricoes = self.app.seletivas.listar_inscricoes(self.email)
        if not inscricoes:
            print("\nVocê não está inscrito(a) em nenhuma seletiva futura.")
        for s in inscricoes:
            mostrar_seletiva(s)
        tela.pausar()

    def cancelar_inscricao(self) -> None:
        tela.titulo("CANCELAR INSCRIÇÃO")
        inscricoes = self.app.seletivas.listar_inscricoes(self.email)
        if not inscricoes:
            tela.aviso("Você não está inscrito(a) em nenhuma seletiva futura.")
            return
        for s in inscricoes:
            mostrar_seletiva(s)
        print()
        id_seletiva = tela.ler_inteiro("ID da seletiva (0 para voltar): ")
        if id_seletiva is None:
            return
        resultado = self.app.executar(
            lambda: self.app.seletivas.cancelar_inscricao(self.email, id_seletiva)
        )
        if resultado:
            aviso_email(resultado, "Inscrição cancelada.", self.app.email_habilitado)


def main() -> None:
    config = carregar_config()
    config.diretorio_dados.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        filename=config.diretorio_dados / "unidraft.log",
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    aplicar_migracoes(config.database_url)
    engine = criar_engine(config.database_url)
    if not config.email_habilitado:
        print(
            "Aviso: e-mail não configurado (veja backend/.env.example). Notificações desativadas."
        )
    try:
        with criar_fabrica_sessoes(engine)() as sessao:
            servicos = montar_servicos(sessao, criar_notificador(config), HasherSenha())
            app = Aplicacao(sessao, servicos.contas, servicos.seletivas, config.email_habilitado)
            Cli(app).executar()
    except (KeyboardInterrupt, EOFError):
        print("\n\nSaindo do sistema. Até mais!")
    finally:
        engine.dispose()
