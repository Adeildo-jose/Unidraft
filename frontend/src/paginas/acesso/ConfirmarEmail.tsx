import { useMutation } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useSearchParams } from "react-router";
import { api, dados } from "../../api/cliente";
import { Aviso, Carregando } from "../../componentes/Avisos";
import { BotaoLink } from "../../componentes/Botao";
import { TelaAcesso } from "../../componentes/TelaAcesso";

export function ConfirmarEmail() {
  const [parametros] = useSearchParams();
  const token = parametros.get("token") ?? "";
  const { mutate, isPending, isError, isSuccess, error } = useMutation({
    mutationFn: () => dados(api.POST("/auth/confirmar-email", { body: { token } })),
  });
  const pedido = useRef(false);

  useEffect(() => {
    // Confirma uma única vez, mesmo com o efeito rodando duas vezes em desenvolvimento.
    if (token && !pedido.current) {
      pedido.current = true;
      mutate();
    }
  }, [token, mutate]);

  return (
    <TelaAcesso titulo="Confirmação de e-mail">
      {!token && <Aviso>Este link está incompleto. Abra o link exatamente como chegou no e-mail.</Aviso>}
      {isPending && token && <Carregando texto="Confirmando seu e-mail…" />}
      {isError && (
        <div className="space-y-4">
          <Aviso>{error.message}</Aviso>
          <p className="text-grafite">Na tela de entrar você pode pedir um link novo.</p>
          <BotaoLink to="/entrar" variante="contorno">
            Ir para a tela de entrar
          </BotaoLink>
        </div>
      )}
      {isSuccess && (
        <div className="space-y-4">
          <Aviso tipo="sucesso">E-mail confirmado. Sua conta está ativa.</Aviso>
          <BotaoLink to="/entrar">Entrar</BotaoLink>
        </div>
      )}
    </TelaAcesso>
  );
}
