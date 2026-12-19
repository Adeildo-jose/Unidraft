import { useQuery, useQueryClient } from "@tanstack/react-query";
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { chaves } from "../api/consultas";
import { aoExpirar, api, dados, definirToken, type Usuario } from "../api/cliente";

const CHAVE = "unidraft.sessao";

type SessaoSalva = { token: string; expiraEm: number };

function lerSalva(): SessaoSalva | null {
  try {
    const salva = JSON.parse(localStorage.getItem(CHAVE) ?? "null") as SessaoSalva | null;
    return salva && salva.expiraEm > Date.now() ? salva : null;
  } catch {
    return null;
  }
}

type ValorSessao = {
  usuario: Usuario | null;
  /** Há um token salvo, mas o perfil ainda está carregando. */
  carregando: boolean;
  entrar: (email: string, senha: string) => Promise<Usuario>;
  sair: () => void;
};

const ContextoSessao = createContext<ValorSessao | null>(null);

export function ProvedorSessao({ children }: { children: ReactNode }) {
  const cliente = useQueryClient();
  const [sessao, setSessao] = useState<SessaoSalva | null>(() => {
    const salva = lerSalva();
    definirToken(salva?.token ?? null);
    return salva;
  });

  const sair = useCallback(() => {
    localStorage.removeItem(CHAVE);
    definirToken(null);
    setSessao(null);
    cliente.removeQueries({ queryKey: chaves.eu });
    cliente.removeQueries({ queryKey: ["coordenacao"] });
    cliente.invalidateQueries({ queryKey: chaves.seletivas });
  }, [cliente]);

  // A API recusou o token (expirou ou a senha mudou em outro aparelho).
  useEffect(() => aoExpirar(sair), [sair]);

  // Encerra a sessão no horário em que o token expira.
  useEffect(() => {
    if (!sessao) return;
    const tempo = setTimeout(sair, sessao.expiraEm - Date.now());
    return () => clearTimeout(tempo);
  }, [sessao, sair]);

  const eu = useQuery({
    queryKey: chaves.eu,
    queryFn: () => dados(api.GET("/me")),
    enabled: sessao !== null,
    staleTime: 60_000,
  });

  const entrar = useCallback(
    async (email: string, senha: string) => {
      const resposta = await dados(
        api.POST("/auth/login", {
          body: { username: email, password: senha, scope: "" },
          bodySerializer: (corpo) => new URLSearchParams(corpo as Record<string, string>),
          headers: { "Content-Type": "application/x-www-form-urlencoded" },
        }),
      );
      const nova = {
        token: resposta.access_token,
        expiraEm: Date.now() + resposta.expira_em_segundos * 1000,
      };
      localStorage.setItem(CHAVE, JSON.stringify(nova));
      definirToken(nova.token);
      cliente.setQueryData(chaves.eu, resposta.usuario);
      setSessao(nova);
      cliente.invalidateQueries({ queryKey: chaves.seletivas });
      return resposta.usuario;
    },
    [cliente],
  );

  const valor = useMemo<ValorSessao>(
    () => ({
      usuario: sessao ? (eu.data ?? null) : null,
      carregando: sessao !== null && eu.isPending,
      entrar,
      sair,
    }),
    [sessao, eu.data, eu.isPending, entrar, sair],
  );

  return <ContextoSessao.Provider value={valor}>{children}</ContextoSessao.Provider>;
}

export function useSessao(): ValorSessao {
  const valor = useContext(ContextoSessao);
  if (!valor) throw new Error("useSessao precisa estar dentro de <ProvedorSessao>.");
  return valor;
}
