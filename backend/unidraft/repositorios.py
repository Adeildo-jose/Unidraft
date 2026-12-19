"""Repositórios: leem e gravam entidades do domínio no banco de dados.

Os serviços só conhecem estes métodos e recebem/devolvem entidades do domínio
(unidraft.modelos); as tabelas do SQLAlchemy nunca saem daqui.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from unidraft.db.tabelas import InscricaoTabela, SeletivaTabela, UsuarioTabela
from unidraft.modelos import ModalidadeSeletiva, Seletiva, StatusSeletiva, Usuario
from unidraft.validacao import normalizar_email


def _usuario(linha: UsuarioTabela) -> Usuario:
    return Usuario(
        id=linha.id,
        nome=linha.nome,
        email=linha.email,
        senha_hash=linha.senha_hash,
        modalidade=linha.modalidade,
        funcao=linha.funcao,
        esporte=linha.esporte or "",
    )


def _seletiva(linha: SeletivaTabela) -> Seletiva:
    return Seletiva(
        id=linha.id,
        esporte=linha.esporte,
        modalidade=linha.modalidade,
        # Sempre em UTC, mesmo quando a linha vem da memória da sessão sem reler o banco.
        data_hora=linha.data_hora.astimezone(UTC),
        limite=linha.limite,
        email_tecnico=linha.tecnico.email if linha.tecnico else "",
        nome_tecnico=linha.tecnico.nome if linha.tecnico else "",
        inscritos=[inscricao.atleta.email for inscricao in linha.inscricoes],
        status=linha.status,
    )


class RepositorioUsuarios:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def _linha(self, email: str) -> UsuarioTabela | None:
        consulta = select(UsuarioTabela).where(UsuarioTabela.email == normalizar_email(email))
        return self._sessao.scalar(consulta)

    def obter(self, email: str) -> Usuario | None:
        linha = self._linha(email)
        return _usuario(linha) if linha else None

    def obter_por_id(self, id_usuario: int) -> Usuario | None:
        linha = self._sessao.get(UsuarioTabela, id_usuario)
        return _usuario(linha) if linha else None

    def obter_varios(self, emails: Iterable[str]) -> list[Usuario]:
        """Usuários com os e-mails indicados, na mesma ordem."""
        emails = list(emails)
        consulta = select(UsuarioTabela).where(UsuarioTabela.email.in_(emails))
        por_email = {linha.email: _usuario(linha) for linha in self._sessao.scalars(consulta)}
        return [por_email[email] for email in emails if email in por_email]

    def existe(self, email: str) -> bool:
        return self._linha(email) is not None

    def salvar(self, usuario: Usuario) -> Usuario:
        """Insere (se ainda não tem id) ou atualiza o usuário."""
        if usuario.id is None:
            linha = UsuarioTabela()
            self._sessao.add(linha)
        else:
            linha = self._sessao.get_one(UsuarioTabela, usuario.id)
        linha.nome = usuario.nome
        linha.email = normalizar_email(usuario.email)
        linha.senha_hash = usuario.senha_hash
        linha.funcao = usuario.funcao
        linha.modalidade = usuario.modalidade
        linha.esporte = usuario.esporte or None
        self._sessao.flush()
        usuario.id = linha.id
        return usuario

    def remover(self, email: str) -> None:
        linha = self._linha(email)
        if linha is not None:
            self._sessao.delete(linha)
            self._sessao.flush()
            # O banco apaga as inscrições (CASCADE) e desvincula as seletivas
            # (SET NULL); descartamos o que estiver em memória para não ficar velho.
            self._sessao.expire_all()


class RepositorioSeletivas:
    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def obter(self, id_seletiva: int, bloquear: bool = False) -> Seletiva | None:
        """Busca uma seletiva.

        Com bloquear=True a linha fica travada até o fim da transação (SELECT ...
        FOR UPDATE no PostgreSQL): duas inscrições simultâneas não conseguem
        ocupar a mesma última vaga.
        """
        consulta = select(SeletivaTabela).where(SeletivaTabela.id == id_seletiva)
        if bloquear:
            consulta = consulta.with_for_update(of=SeletivaTabela).execution_options(
                populate_existing=True
            )
        linha = self._sessao.scalar(consulta)
        return _seletiva(linha) if linha else None

    def listar(
        self,
        *,
        esporte: str | None = None,
        modalidades: Collection[ModalidadeSeletiva] | None = None,
        email_tecnico: str | None = None,
        email_inscrito: str | None = None,
        ativas_em: datetime | None = None,
    ) -> list[Seletiva]:
        """Lista seletivas por data, aplicando os filtros informados.

        ativas_em: só as abertas que acontecem depois desse momento.
        """
        consulta = select(SeletivaTabela).order_by(SeletivaTabela.data_hora, SeletivaTabela.id)
        if esporte is not None:
            consulta = consulta.where(SeletivaTabela.esporte == esporte)
        if modalidades is not None:
            consulta = consulta.where(SeletivaTabela.modalidade.in_(list(modalidades)))
        if email_tecnico is not None:
            consulta = consulta.where(
                SeletivaTabela.tecnico.has(UsuarioTabela.email == normalizar_email(email_tecnico))
            )
        if email_inscrito is not None:
            consulta = consulta.where(
                SeletivaTabela.inscricoes.any(
                    InscricaoTabela.atleta.has(
                        UsuarioTabela.email == normalizar_email(email_inscrito)
                    )
                )
            )
        if ativas_em is not None:
            consulta = consulta.where(
                SeletivaTabela.status == StatusSeletiva.ABERTA,
                SeletivaTabela.data_hora > ativas_em,
            )
        return [_seletiva(linha) for linha in self._sessao.scalars(consulta).unique()]

    def salvar(self, seletiva: Seletiva) -> Seletiva:
        """Insere (se ainda não tem id) ou atualiza a seletiva e suas inscrições."""
        if seletiva.id is None:
            linha = SeletivaTabela()
            self._sessao.add(linha)
        else:
            linha = self._sessao.get_one(SeletivaTabela, seletiva.id)

        linha.esporte = seletiva.esporte
        linha.modalidade = seletiva.modalidade
        linha.data_hora = seletiva.data_hora
        linha.limite = seletiva.limite
        linha.status = seletiva.status
        linha.tecnico_id = self._id_usuario(seletiva.email_tecnico)
        self._sincronizar_inscricoes(linha, seletiva.inscritos)

        self._sessao.flush()
        seletiva.id = linha.id
        return seletiva

    def _sincronizar_inscricoes(self, linha: SeletivaTabela, inscritos: list[str]) -> None:
        desejados = set(inscritos)
        atuais = {inscricao.atleta.email: inscricao for inscricao in linha.inscricoes}
        for email, inscricao in atuais.items():
            if email not in desejados:
                linha.inscricoes.remove(inscricao)
        novos = [email for email in inscritos if email not in atuais]
        if novos:
            consulta = select(UsuarioTabela).where(UsuarioTabela.email.in_(novos))
            por_email = {usuario.email: usuario for usuario in self._sessao.scalars(consulta)}
            for email in novos:
                linha.inscricoes.append(InscricaoTabela(atleta=por_email[email]))

    def _id_usuario(self, email: str) -> int | None:
        if not email:
            return None
        consulta = select(UsuarioTabela.id).where(UsuarioTabela.email == normalizar_email(email))
        return self._sessao.scalar(consulta)
