"""Textos dos e-mails enviados pelo sistema. Cada função devolve (assunto, corpo)."""

from unidraft.modelos import Inscricao, Resultado, Seletiva, Usuario

ASSINATURA = "\n\nAtenciosamente,\nEquipe Unidraft"
Email = tuple[str, str]

NOMES_RESULTADO = {
    Resultado.APROVADO: "Aprovado(a)",
    Resultado.SUPLENTE: "Suplente",
    Resultado.REPROVADO: "Não aprovado(a) desta vez",
    Resultado.AUSENTE: "Ausente",
}


def _detalhes(seletiva: Seletiva) -> str:
    return (
        f"{seletiva.titulo} (#{seletiva.id})\n"
        f"Esporte: {seletiva.esporte} ({seletiva.modalidade})\n"
        f"Data: {seletiva.data_formatada()}\n"
        f"Local: {seletiva.local}\n"
        f"Vagas: {len(seletiva.confirmadas)}/{seletiva.limite} preenchidas"
    )


# ------------------------------------------------------------------ conta


def confirmar_email(usuario: Usuario, link: str) -> Email:
    return "Confirme seu e-mail no Unidraft", (
        f"Olá, {usuario.nome}!\n\nPara ativar sua conta, confirme seu e-mail pelo link abaixo "
        f"(válido por 48 horas):\n\n{link}\n\n"
        f"Se você não criou esta conta, ignore esta mensagem.{ASSINATURA}"
    )


def redefinir_senha(usuario: Usuario, link: str) -> Email:
    return "Redefinição de senha do Unidraft", (
        f"Olá, {usuario.nome}!\n\nRecebemos um pedido para redefinir sua senha. Use o link "
        f"abaixo (válido por 30 minutos, uma única vez):\n\n{link}\n\n"
        f"Se não foi você, ignore esta mensagem: sua senha continua a mesma.{ASSINATURA}"
    )


def tecnico_aprovado(tecnico: Usuario) -> Email:
    return "Sua conta de técnico foi aprovada", (
        f"Olá, {tecnico.nome}!\n\nA coordenação de esportes aprovou sua conta. Você já pode "
        f"criar seletivas no Unidraft.{ASSINATURA}"
    )


def tecnico_recusado(tecnico: Usuario) -> Email:
    return "Sua conta de técnico não foi aprovada", (
        f"Olá, {tecnico.nome}.\n\nA coordenação de esportes não aprovou sua conta de técnico. "
        f"Em caso de dúvida, procure a coordenação.{ASSINATURA}"
    )


# -------------------------------------------------------------- inscrições


def inscricao_realizada(seletiva: Seletiva, atleta: Usuario) -> Email:
    return f"Nova inscrição: {seletiva.titulo}", (
        f"Olá,\n\n{atleta.nome} ({atleta.email}) se inscreveu na sua seletiva.\n\n"
        f"{_detalhes(seletiva)}{ASSINATURA}"
    )


def inscricao_cancelada(seletiva: Seletiva, atleta: Usuario) -> Email:
    return f"Inscrição cancelada: {seletiva.titulo}", (
        f"Olá,\n\n{atleta.nome} ({atleta.email}) cancelou a inscrição na sua seletiva.\n\n"
        f"{_detalhes(seletiva)}{ASSINATURA}"
    )


def entrou_na_espera(seletiva: Seletiva, posicao: int) -> Email:
    return f"Você está na lista de espera: {seletiva.titulo}", (
        f"Olá,\n\nA seletiva está lotada, então você entrou na lista de espera na posição "
        f"{posicao}. Se uma vaga abrir, avisaremos por e-mail.\n\n{_detalhes(seletiva)}{ASSINATURA}"
    )


def vaga_liberada(seletiva: Seletiva) -> Email:
    return f"Sua vaga foi confirmada: {seletiva.titulo}", (
        f"Boa notícia!\n\nUma vaga abriu e sua inscrição saiu da lista de espera: agora ela está "
        f"confirmada.\n\n{_detalhes(seletiva)}{ASSINATURA}"
    )


# --------------------------------------------------------------- seletivas


def seletiva_cancelada(seletiva: Seletiva) -> Email:
    return f"Seletiva cancelada: {seletiva.titulo}", (
        "Olá,\n\nInformamos que a seletiva em que você estava inscrito(a) foi cancelada "
        f"pelo técnico.\n\n{_detalhes(seletiva)}{ASSINATURA}"
    )


def seletiva_alterada(seletiva: Seletiva) -> Email:
    return f"Seletiva atualizada: {seletiva.titulo}", (
        "Olá,\n\nO técnico atualizou as informações de uma seletiva em que você está "
        f"inscrito(a). Confira os dados atuais:\n\n{_detalhes(seletiva)}{ASSINATURA}"
    )


def lembrete(seletiva: Seletiva) -> Email:
    return f"Lembrete: {seletiva.titulo} é amanhã", (
        f"Olá,\n\nSua seletiva acontece em menos de 24 horas. Não se esqueça!\n\n"
        f"{_detalhes(seletiva)}\n\nRequisitos: {seletiva.requisitos or 'nenhum informado'}"
        f"{ASSINATURA}"
    )


def resultado_publicado(seletiva: Seletiva, inscricao: Inscricao) -> Email:
    assert inscricao.resultado is not None
    linhas = [f"Resultado: {NOMES_RESULTADO[inscricao.resultado]}"]
    if inscricao.notas:
        linhas += [f"  {criterio}: {nota:g}" for criterio, nota in inscricao.notas.items()]
        linhas.append(f"  Média: {inscricao.media:g}")
    if inscricao.observacao:
        linhas.append(f"Observação do técnico: {inscricao.observacao}")
    return f"Resultado da seletiva: {seletiva.titulo}", (
        "Olá,\n\nO resultado da seletiva foi publicado.\n\n"
        + "\n".join(linhas)
        + f"\n\n{_detalhes(seletiva)}{ASSINATURA}"
    )
