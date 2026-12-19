import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api, dados } from "../../api/cliente";
import { Aviso } from "../../componentes/Avisos";
import { Botao } from "../../componentes/Botao";
import { Campo, classeEntrada } from "../../componentes/Campo";
import { EntradaSenha } from "../../componentes/CampoSenha";
import { TelaAcesso } from "../../componentes/TelaAcesso";
import { useSessao } from "../../sessao/Sessao";
import { destinoSeguro } from "../../util/navegacao";

export function Entrar() {
  const { entrar } = useSessao();
  const navegar = useNavigate();
  const [parametros] = useSearchParams();
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");

  const login = useMutation({
    mutationFn: () => entrar(email.trim(), senha),
    onSuccess: () => navegar(destinoSeguro(parametros.get("volta")), { replace: true }),
  });
  const reenviar = useMutation({
    mutationFn: () => dados(api.POST("/auth/reenviar-confirmacao", { body: { email: email.trim() } })),
  });
  const naoConfirmado = login.error?.status === 403;
  const sufixo = parametros.size ? `?${parametros}` : "";

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    reenviar.reset();
    login.mutate();
  }

  return (
    <TelaAcesso
      titulo="Entrar"
      apoio="Use o e-mail institucional e a senha da sua conta."
      rodape={
        <>
          Ainda não tem conta?{" "}
          <Link to={`/cadastro${sufixo}`} className="font-semibold text-quadra underline-offset-4 hover:underline">
            Criar conta
          </Link>
        </>
      }
    >
      <form onSubmit={enviar} className="space-y-5" noValidate>
        {login.error && !reenviar.isSuccess && <Aviso>{login.error.message}</Aviso>}
        {naoConfirmado && !reenviar.isSuccess && (
          <Botao variante="contorno" tamanho="pequeno" carregando={reenviar.isPending} onClick={() => reenviar.mutate()}>
            Reenviar o link de confirmação
          </Botao>
        )}
        {reenviar.isSuccess && (
          <Aviso tipo="sucesso">Enviamos um novo link para {email.trim()}. Confira também o spam.</Aviso>
        )}
        <Campo rotulo="E-mail">
          <input
            type="email"
            autoComplete="username"
            required
            value={email}
            onChange={(evento) => setEmail(evento.target.value)}
            placeholder="nome.sobrenome@ufrpe.br"
            className={classeEntrada}
          />
        </Campo>
        <Campo rotulo="Senha">
          <EntradaSenha
            autoComplete="current-password"
            required
            value={senha}
            onChange={(evento) => setSenha(evento.target.value)}
          />
        </Campo>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <Botao type="submit" carregando={login.isPending} disabled={!email || !senha}>
            Entrar
          </Botao>
          <Link to="/recuperar-senha" className="text-sm font-semibold text-quadra underline-offset-4 hover:underline">
            Esqueci minha senha
          </Link>
        </div>
      </form>
    </TelaAcesso>
  );
}
