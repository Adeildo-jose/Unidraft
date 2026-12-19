import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router";
import { api, dados } from "../../api/cliente";
import { Aviso } from "../../componentes/Avisos";
import { Botao, BotaoLink } from "../../componentes/Botao";
import { Campo, classeEntrada } from "../../componentes/Campo";
import { EntradaSenha, RegrasSenha } from "../../componentes/CampoSenha";
import { TelaAcesso } from "../../componentes/TelaAcesso";
import { senhaValida } from "../../util/senha";

export function RecuperarSenha() {
  const [email, setEmail] = useState("");
  const pedido = useMutation({
    mutationFn: () => dados(api.POST("/auth/recuperar-senha", { body: { email: email.trim() } })),
  });

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    pedido.mutate();
  }

  return (
    <TelaAcesso
      titulo="Esqueci minha senha"
      apoio="Enviamos um link para você criar uma senha nova."
      rodape={
        <Link to="/entrar" className="font-semibold text-quadra underline-offset-4 hover:underline">
          Voltar para entrar
        </Link>
      }
    >
      {pedido.isSuccess ? (
        <Aviso tipo="sucesso">
          Se existe uma conta com {email.trim()}, o link já está a caminho. Ele vale por 30 minutos e funciona uma
          única vez.
        </Aviso>
      ) : (
        <form onSubmit={enviar} className="space-y-5">
          {pedido.error && <Aviso>{pedido.error.message}</Aviso>}
          <Campo rotulo="E-mail da conta">
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className={classeEntrada}
            />
          </Campo>
          <Botao type="submit" carregando={pedido.isPending} disabled={!email.trim()}>
            Enviar link
          </Botao>
        </form>
      )}
    </TelaAcesso>
  );
}

export function RedefinirSenha() {
  const [parametros] = useSearchParams();
  const token = parametros.get("token") ?? "";
  const [senha, setSenha] = useState("");
  const redefinir = useMutation({
    mutationFn: () => dados(api.POST("/auth/redefinir-senha", { body: { token, nova_senha: senha } })),
  });

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    if (senhaValida(senha)) redefinir.mutate();
  }

  return (
    <TelaAcesso titulo="Criar senha nova">
      {redefinir.isSuccess ? (
        <div className="space-y-4">
          <Aviso tipo="sucesso">
            Senha alterada. Por segurança, as sessões abertas em outros aparelhos foram encerradas.
          </Aviso>
          <BotaoLink to="/entrar">Entrar com a senha nova</BotaoLink>
        </div>
      ) : (
        <form onSubmit={enviar} className="space-y-5">
          {!token && <Aviso>Este link está incompleto. Abra o link exatamente como chegou no e-mail.</Aviso>}
          {redefinir.error && (
            <Aviso>
              {redefinir.error.message}{" "}
              <Link to="/recuperar-senha" className="underline">
                Pedir um link novo
              </Link>
            </Aviso>
          )}
          <Campo rotulo="Senha nova">
            <EntradaSenha autoComplete="new-password" value={senha} onChange={(e) => setSenha(e.target.value)} />
          </Campo>
          <RegrasSenha senha={senha} />
          <Botao type="submit" carregando={redefinir.isPending} disabled={!token || !senhaValida(senha)}>
            Salvar senha nova
          </Botao>
        </form>
      )}
    </TelaAcesso>
  );
}
