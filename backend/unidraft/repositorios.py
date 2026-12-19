"""Repositórios: leem e gravam entidades do domínio no banco de dados.

Os serviços só conhecem estes métodos e recebem/devolvem entidades do domínio
(unidraft.modelos); as tabelas do SQLAlchemy nunca saem daqui.
"""

from __future__ import annotations

from collections.abc import Collection, Iterable
from dataclasses import dataclass
from datetime import UTC, datetime

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from unidraft.db.tabelas import InscricaoTabela, SeletivaTabela, UsuarioTabela
from unidraft.modelos import (
    Funcao,
    Inscricao,
    ModalidadeSeletiva,
    Resultado,
    Seletiva,
    StatusConta,
    StatusInscricao,
    StatusSeletiva,
    Usuario,
)
from unidraft.validacao import normalizar_email

# ------------------------------------------------------------- conversões


def _usuario(linha: UsuarioTabela) -> Usuario:
    return Usuario(
        id=linha.id,
        nome=linha.nome,
        email=linha.email,
        senha_hash=linha.senha_hash,
        modalidade=linha.modalidade,
        funcao=linha.funcao,
        esporte=linha.esporte or "",
        status=linha.status,
        email_confirmado=linha.email_confirmado,
        curso=linha.curso,
        periodo=linha.periodo,
        posicao=linha.posicao,
        altura_cm=linha.altura_cm,
        experiencia=linha.experiencia,
        criado_em=linha.criado_em,
    )


def _inscricao(linha: InscricaoTabela) -> Inscricao:
    return Inscricao(
        id=linha.id,
        email_atleta=linha.atleta.email,
        nome_atleta=linha.atleta.nome,
        status=linha.status,
        resultado=linha.resultado,
        notas=dict(linha.notas or {}),
        observacao=linha.observacao,
        criada_em=linha.criada_em,
    )


def _seletiva(linha: SeletivaTabela) -> Seletiva:
    return Seletiva(
        id=linha.id,
        titulo=linha.titulo,
        descricao=linha.descricao,
        esporte=linha.esporte,
        modalidade=linha.modalidade,
        local=linha.local,
        requisitos=linha.requisitos,
        # Sempre em UTC, mesmo quando a linha vem da memória da sessão sem reler o banco.
        data_hora=linha.data_hora.astimezone(UTC),
        prazo_inscricao=linha.prazo_inscricao.astimezone(UTC),
        limite=linha.limite,
        criterios=list(linha.criterios),
        status=linha.status,
        lembrete_enviado=linha.lembrete_enviado,
        email_tecnico=linha.tecnico.email if linha.tecnico else "",
        nome_tecnico=linha.tecnico.nome if linha.tecnico else "",
        inscricoes=[_inscricao(i) for i in linha.inscricoes],
    )


# ---------------------------------------------------------------- usuários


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

    def listar(
        self, funcao: Funcao | None = None, status: StatusConta | None = None
    ) -> list[Usuario]:
        consulta = select(UsuarioTabela).order_by(UsuarioTabela.criado_em, UsuarioTabela.id)
        if funcao is not None:
            consulta = consulta.where(UsuarioTabela.funcao == funcao)
        if status is not None:
            consulta = consulta.where(UsuarioTabela.status == status)
        return [_usuario(linha) for linha in self._sessao.scalars(consulta)]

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
        linha.status = usuario.status
        linha.email_confirmado = usuario.email_confirmado
        linha.curso = usuario.curso
        linha.periodo = usuario.periodo
        linha.posicao = usuario.posicao
        linha.altura_cm = usuario.altura_cm
        linha.experiencia = usuario.experiencia
        self._sessao.flush()
        usuario.id = linha.id
        usuario.criado_em = linha.criado_em
        return usuario

    def remover(self, email: str) -> None:
        linha = self._linha(email)
        if linha is not None:
            self._sessao.delete(linha)
            self._sessao.flush()
            # O banco apaga as inscrições (CASCADE) e desvincula as seletivas
            # (SET NULL); descartamos o que estiver em memória para não ficar velho.
            self._sessao.expire_all()


# --------------------------------------------------------------- seletivas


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
        de: datetime | None = None,
        ate: datetime | None = None,
        busca: str | None = None,
    ) -> list[Seletiva]:
        """Lista seletivas por data, aplicando os filtros informados.

        ativas_em: só as abertas que acontecem depois desse momento.
        de / ate: intervalo da data da seletiva.
        busca: trecho procurado no título, na descrição ou no local.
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
        if de is not None:
            consulta = consulta.where(SeletivaTabela.data_hora >= de)
        if ate is not None:
            consulta = consulta.where(SeletivaTabela.data_hora <= ate)
        if busca:
            termo = f"%{busca.strip().lower()}%"
            consulta = consulta.where(
                or_(
                    func.lower(SeletivaTabela.titulo).like(termo),
                    func.lower(SeletivaTabela.descricao).like(termo),
                    func.lower(SeletivaTabela.local).like(termo),
                )
            )
        return [_seletiva(linha) for linha in self._sessao.scalars(consulta).unique()]

    def para_lembrete(self, depois_de: datetime, ate: datetime) -> list[Seletiva]:
        """Seletivas abertas nesse intervalo que ainda não tiveram lembrete enviado."""
        consulta = (
            select(SeletivaTabela)
            .where(
                SeletivaTabela.status == StatusSeletiva.ABERTA,
                SeletivaTabela.lembrete_enviado.is_(False),
                SeletivaTabela.data_hora > depois_de,
                SeletivaTabela.data_hora <= ate,
            )
            .order_by(SeletivaTabela.data_hora)
        )
        return [_seletiva(linha) for linha in self._sessao.scalars(consulta).unique()]

    def salvar(self, seletiva: Seletiva) -> Seletiva:
        """Insere (se ainda não tem id) ou atualiza a seletiva e suas inscrições."""
        if seletiva.id is None:
            linha = SeletivaTabela()
            self._sessao.add(linha)
        else:
            linha = self._sessao.get_one(SeletivaTabela, seletiva.id)

        linha.titulo = seletiva.titulo
        linha.descricao = seletiva.descricao
        linha.esporte = seletiva.esporte
        linha.modalidade = seletiva.modalidade
        linha.local = seletiva.local
        linha.requisitos = seletiva.requisitos
        linha.data_hora = seletiva.data_hora
        linha.prazo_inscricao = seletiva.prazo_inscricao
        linha.limite = seletiva.limite
        linha.criterios = list(seletiva.criterios)
        linha.status = seletiva.status
        linha.lembrete_enviado = seletiva.lembrete_enviado
        linha.tecnico_id = self._id_usuario(seletiva.email_tecnico)
        self._sincronizar_inscricoes(linha, seletiva.inscricoes)

        self._sessao.flush()
        seletiva.id = linha.id
        for inscricao, linha_inscricao in zip(seletiva.inscricoes, linha.inscricoes, strict=True):
            inscricao.id = linha_inscricao.id
            inscricao.criada_em = linha_inscricao.criada_em
        return seletiva

    def _sincronizar_inscricoes(self, linha: SeletivaTabela, inscricoes: list[Inscricao]) -> None:
        desejadas = {i.email_atleta: i for i in inscricoes}
        atuais = {i.atleta.email: i for i in linha.inscricoes}

        for email, linha_inscricao in atuais.items():
            if email not in desejadas:
                linha.inscricoes.remove(linha_inscricao)

        novas = [email for email in desejadas if email not in atuais]
        atletas = {}
        if novas:
            consulta = select(UsuarioTabela).where(UsuarioTabela.email.in_(novas))
            atletas = {usuario.email: usuario for usuario in self._sessao.scalars(consulta)}

        for inscricao in inscricoes:
            linha_inscricao = atuais.get(inscricao.email_atleta)
            if linha_inscricao is None:
                linha_inscricao = InscricaoTabela(atleta=atletas[inscricao.email_atleta])
                linha.inscricoes.append(linha_inscricao)
            linha_inscricao.status = inscricao.status
            linha_inscricao.resultado = inscricao.resultado
            linha_inscricao.notas = dict(inscricao.notas)
            linha_inscricao.observacao = inscricao.observacao

    def _id_usuario(self, email: str) -> int | None:
        if not email:
            return None
        consulta = select(UsuarioTabela.id).where(UsuarioTabela.email == normalizar_email(email))
        return self._sessao.scalar(consulta)


# ------------------------------------------------------------------ painel


@dataclass(frozen=True)
class Contagens:
    usuarios: dict[tuple[Funcao, StatusConta], int]
    seletivas: dict[StatusSeletiva, int]
    inscricoes: dict[tuple[StatusInscricao, Resultado | None], int]
    por_esporte: dict[str, tuple[int, int]]  # esporte -> (seletivas, inscrições confirmadas)


class RepositorioPainel:
    """Consultas agregadas (GROUP BY) para o painel da coordenação."""

    def __init__(self, sessao: Session) -> None:
        self._sessao = sessao

    def contagens(self) -> Contagens:
        usuarios = self._sessao.execute(
            select(UsuarioTabela.funcao, UsuarioTabela.status, func.count()).group_by(
                UsuarioTabela.funcao, UsuarioTabela.status
            )
        )
        seletivas = self._sessao.execute(
            select(SeletivaTabela.status, func.count()).group_by(SeletivaTabela.status)
        )
        inscricoes = self._sessao.execute(
            select(InscricaoTabela.status, InscricaoTabela.resultado, func.count()).group_by(
                InscricaoTabela.status, InscricaoTabela.resultado
            )
        )
        confirmadas = func.count(InscricaoTabela.id).filter(
            InscricaoTabela.status == StatusInscricao.CONFIRMADA
        )
        por_esporte = self._sessao.execute(
            select(
                SeletivaTabela.esporte,
                func.count(func.distinct(SeletivaTabela.id)),
                confirmadas,
            )
            .outerjoin(InscricaoTabela, InscricaoTabela.seletiva_id == SeletivaTabela.id)
            .where(SeletivaTabela.status != StatusSeletiva.CANCELADA)
            .group_by(SeletivaTabela.esporte)
        )
        return Contagens(
            usuarios={(f, s): n for f, s, n in usuarios},
            seletivas={s: n for s, n in seletivas},
            inscricoes={(s, r): n for s, r, n in inscricoes},
            por_esporte={e: (n_sel, n_insc) for e, n_sel, n_insc in por_esporte},
        )
