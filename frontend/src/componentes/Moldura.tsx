import { useState } from "react";
import { NavLink, Outlet, ScrollRestoration, useLocation } from "react-router";
import { useSessao } from "../sessao/Sessao";
import { BotaoLink } from "./Botao";
import { Marca } from "./Marca";

function itensDoMenu(funcao: string | undefined) {
  if (funcao === "Técnico")
    return [
      { para: "/painel", texto: "Minhas seletivas" },
      { para: "/seletivas/nova", texto: "Nova seletiva" },
      { para: "/seletivas", texto: "Vitrine" },
      { para: "/perfil", texto: "Perfil" },
    ];
  if (funcao === "Coordenação")
    return [
      { para: "/painel", texto: "Painel" },
      { para: "/seletivas", texto: "Seletivas" },
      { para: "/perfil", texto: "Conta" },
    ];
  if (funcao === "Atleta")
    return [
      { para: "/painel", texto: "Minhas inscrições" },
      { para: "/seletivas", texto: "Seletivas" },
      { para: "/perfil", texto: "Perfil" },
    ];
  return [{ para: "/seletivas", texto: "Seletivas" }];
}

function Cabecalho() {
  const { usuario, sair } = useSessao();
  const [aberto, setAberto] = useState(false);
  const local = useLocation();
  const [caminhoAnterior, setCaminhoAnterior] = useState(local.pathname);
  if (caminhoAnterior !== local.pathname) {
    // Fecha o menu do celular ao trocar de página.
    setCaminhoAnterior(local.pathname);
    setAberto(false);
  }
  const itens = itensDoMenu(usuario?.funcao);

  const classeLink = ({ isActive }: { isActive: boolean }) =>
    `rounded-md px-3 py-2 text-[0.95rem] font-medium transition-colors ${
      isActive ? "bg-white/12 text-white" : "text-white/80 hover:text-white"
    }`;

  const acoesConta = usuario ? (
    <button
      type="button"
      onClick={sair}
      className="rounded-md px-3 py-2 text-[0.95rem] font-medium text-white/80 hover:text-white"
    >
      Sair
    </button>
  ) : (
    <>
      <NavLink to="/entrar" className={classeLink}>
        Entrar
      </NavLink>
      <BotaoLink to="/cadastro" tamanho="pequeno">
        Criar conta
      </BotaoLink>
    </>
  );

  return (
    <header className="bg-quadra-escura">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between gap-4 px-5">
        <Marca />
        <nav aria-label="Principal" className="hidden items-center gap-1 md:flex">
          {itens.map((item) => (
            <NavLink key={item.para} to={item.para} end className={classeLink}>
              {item.texto}
            </NavLink>
          ))}
          <span className="mx-2 h-5 w-px bg-white/20" aria-hidden="true" />
          {acoesConta}
        </nav>
        <button
          type="button"
          className="rounded-md px-3 py-2 font-medium text-white md:hidden"
          aria-expanded={aberto}
          aria-controls="menu-celular"
          onClick={() => setAberto((valor) => !valor)}
        >
          {aberto ? "Fechar" : "Menu"}
        </button>
      </div>
      {aberto && (
        <nav id="menu-celular" aria-label="Principal" className="flex flex-col gap-1 border-t border-white/10 px-5 py-3 md:hidden">
          {itens.map((item) => (
            <NavLink key={item.para} to={item.para} end className={classeLink}>
              {item.texto}
            </NavLink>
          ))}
          <div className="mt-2 flex items-center gap-2">{acoesConta}</div>
        </nav>
      )}
    </header>
  );
}

function Rodape() {
  return (
    <footer className="mt-24 border-t border-risco">
      <div className="mx-auto flex max-w-6xl flex-col gap-2 px-5 py-8 text-sm text-grafite sm:flex-row sm:justify-between">
        <p>Unidraft, seletivas das equipes esportivas da UFRPE.</p>
        <p>Projeto acadêmico independente, sem vínculo oficial com a universidade.</p>
      </div>
    </footer>
  );
}

export function Moldura() {
  return (
    <div className="flex min-h-dvh flex-col">
      <a
        href="#conteudo"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-3 focus:z-10 focus:rounded-md focus:bg-white focus:px-4 focus:py-2"
      >
        Pular para o conteúdo
      </a>
      <Cabecalho />
      <main id="conteudo" className="flex-1">
        <Outlet />
      </main>
      <Rodape />
      <ScrollRestoration />
    </div>
  );
}

/** Largura e respiro padrão das páginas internas. */
export function Pagina({ titulo, apoio, acoes, children }: {
  titulo: string;
  apoio?: React.ReactNode;
  acoes?: React.ReactNode;
  children: React.ReactNode;
}) {
  return (
    <div className="mx-auto max-w-6xl px-5 pt-10 sm:pt-14">
      <div className="mb-8 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-4xl font-extrabold text-quadra-escura sm:text-5xl">{titulo}</h1>
          {apoio && <div className="mt-2 max-w-2xl text-lg text-grafite">{apoio}</div>}
        </div>
        {acoes && <div className="flex flex-wrap gap-3">{acoes}</div>}
      </div>
      {children}
    </div>
  );
}
