import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router";
import { useSessao } from "../sessao/Sessao";
import { Carregando } from "./Avisos";

type Funcao = "Atleta" | "Técnico" | "Coordenação";

/** Só mostra a página para quem está logado (e, se indicado, com a função certa). */
export function ExigeLogin({ funcoes, children }: { funcoes?: Funcao[]; children: ReactNode }) {
  const { usuario, carregando } = useSessao();
  const local = useLocation();
  if (carregando) return <div className="mx-auto max-w-6xl px-5"><Carregando /></div>;
  if (!usuario) {
    const volta = encodeURIComponent(local.pathname + local.search);
    return <Navigate to={`/entrar?volta=${volta}`} replace />;
  }
  if (funcoes && !funcoes.includes(usuario.funcao as Funcao)) return <Navigate to="/painel" replace />;
  return children;
}
