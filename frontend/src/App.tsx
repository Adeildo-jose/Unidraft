import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { lazy, Suspense, type ReactNode } from "react";
import { createBrowserRouter, RouterProvider } from "react-router";
import { Carregando } from "./componentes/Avisos";
import { ExigeLogin } from "./componentes/ExigeLogin";
import { Moldura } from "./componentes/Moldura";
import { Cadastro } from "./paginas/acesso/Cadastro";
import { ConfirmarEmail } from "./paginas/acesso/ConfirmarEmail";
import { Entrar } from "./paginas/acesso/Entrar";
import { RecuperarSenha, RedefinirSenha } from "./paginas/acesso/RecuperarSenha";
import { DetalheSeletiva } from "./paginas/DetalheSeletiva";
import { Inicio } from "./paginas/Inicio";
import { NaoEncontrado } from "./paginas/NaoEncontrado";
import { Painel } from "./paginas/Painel";
import { Vitrine } from "./paginas/Vitrine";
import { ProvedorSessao } from "./sessao/Sessao";

// As telas logadas ficam em arquivos separados: quem só visita a vitrine não as baixa.
const Perfil = lazy(() => import("./paginas/Perfil").then((m) => ({ default: m.Perfil })));
const NovaSeletiva = lazy(() => import("./paginas/tecnico/FormSeletiva").then((m) => ({ default: m.NovaSeletiva })));
const EditarSeletiva = lazy(() => import("./paginas/tecnico/FormSeletiva").then((m) => ({ default: m.EditarSeletiva })));
const GerenciarSeletiva = lazy(() =>
  import("./paginas/tecnico/GerenciarSeletiva").then((m) => ({ default: m.GerenciarSeletiva })),
);

function Atrasado({ children }: { children: ReactNode }) {
  return <Suspense fallback={<div className="mx-auto max-w-6xl px-5"><Carregando /></div>}>{children}</Suspense>;
}

function logado(pagina: ReactNode, funcoes?: ("Atleta" | "Técnico" | "Coordenação")[]) {
  return (
    <ExigeLogin funcoes={funcoes}>
      <Atrasado>{pagina}</Atrasado>
    </ExigeLogin>
  );
}

const rotas = createBrowserRouter([
  {
    element: <Moldura />,
    children: [
      { path: "/", element: <Inicio /> },
      { path: "/seletivas", element: <Vitrine /> },
      { path: "/seletivas/nova", element: logado(<NovaSeletiva />, ["Técnico"]) },
      { path: "/seletivas/:id", element: <DetalheSeletiva /> },
      { path: "/seletivas/:id/editar", element: logado(<EditarSeletiva />, ["Técnico"]) },
      { path: "/seletivas/:id/gerenciar", element: logado(<GerenciarSeletiva />, ["Técnico"]) },
      { path: "/entrar", element: <Entrar /> },
      { path: "/cadastro", element: <Cadastro /> },
      { path: "/confirmar-email", element: <ConfirmarEmail /> },
      { path: "/recuperar-senha", element: <RecuperarSenha /> },
      { path: "/redefinir-senha", element: <RedefinirSenha /> },
      { path: "/painel", element: logado(<Painel />) },
      { path: "/perfil", element: logado(<Perfil />) },
      { path: "*", element: <NaoEncontrado /> },
    ],
  },
]);

const cliente = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 20_000,
      // Erros 4xx (sem permissão, não encontrado) não melhoram tentando de novo.
      retry: (tentativas, erro) => (erro.status === 0 || erro.status >= 500) && tentativas < 2,
      refetchOnWindowFocus: false,
    },
  },
});

export function App() {
  return (
    <QueryClientProvider client={cliente}>
      <ProvedorSessao>
        <RouterProvider router={rotas} />
      </ProvedorSessao>
    </QueryClientProvider>
  );
}
