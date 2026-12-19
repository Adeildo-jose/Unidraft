import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { createMemoryRouter, RouterProvider } from "react-router";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ProvedorSessao, useSessao } from "../../sessao/Sessao";
import { Entrar } from "./Entrar";

// O cliente da API guarda o fetch ao ser criado, então o falso precisa existir antes do import.
const fetchFalso = vi.hoisted(() => {
  const falso = vi.fn<(entrada: Request) => Promise<Response>>();
  globalThis.fetch = falso as unknown as typeof fetch;
  return falso;
});

const ana = {
  id: 3,
  nome: "Ana Clara Ramos",
  email: "ana.ramos@ufrpe.br",
  funcao: "Atleta",
  status: "ativa",
  email_confirmado: true,
  modalidade: "Feminino",
  esporte: "Futsal",
  curso: "",
  periodo: null,
  posicao: "",
  altura_cm: null,
  experiencia: "",
};

const json = (corpo: unknown, status = 200) =>
  Promise.resolve(new Response(JSON.stringify(corpo), { status, headers: { "Content-Type": "application/json" } }));

function Destino() {
  const { usuario } = useSessao();
  return <p>Painel de {usuario?.nome}</p>;
}

function abrir(caminho: string) {
  const cliente = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  const rotas = createMemoryRouter(
    [
      { path: "/entrar", element: <Entrar /> },
      { path: "/painel", element: <Destino /> },
      { path: "/seletivas/:id", element: <Destino /> },
    ],
    { initialEntries: [caminho] },
  );
  render(
    <QueryClientProvider client={cliente}>
      <ProvedorSessao>
        <RouterProvider router={rotas} />
      </ProvedorSessao>
    </QueryClientProvider>,
  );
  return rotas;
}

async function preencher(email: string, senha: string) {
  const usuario = userEvent.setup();
  await usuario.type(screen.getByLabelText("E-mail"), email);
  await usuario.type(screen.getByLabelText("Senha"), senha);
  await usuario.click(screen.getByRole("button", { name: "Entrar" }));
}

beforeEach(() => localStorage.clear());
afterEach(() => fetchFalso.mockReset());

describe("tela de login", () => {
  it("envia o formulário, guarda a sessão e volta para onde a pessoa estava", async () => {
    fetchFalso.mockImplementation(() =>
      json({ access_token: "tok", token_type: "bearer", expira_em_segundos: 3600, usuario: ana }),
    );
    const rotas = abrir("/entrar?volta=/seletivas/4");

    await preencher("ana.ramos@ufrpe.br", "Senha@123");

    expect(await screen.findByText("Painel de Ana Clara Ramos")).toBeInTheDocument();
    expect(rotas.state.location.pathname).toBe("/seletivas/4");

    const pedido = fetchFalso.mock.calls[0]![0];
    expect(pedido.url).toMatch(/\/auth\/login$/);
    expect(new URLSearchParams(await pedido.text()).get("username")).toBe("ana.ramos@ufrpe.br");
    expect(JSON.parse(localStorage.getItem("unidraft.sessao")!)).toMatchObject({ token: "tok" });
  });

  it("não segue um link de volta para outro site", async () => {
    fetchFalso.mockImplementation(() =>
      json({ access_token: "tok", token_type: "bearer", expira_em_segundos: 3600, usuario: ana }),
    );
    const rotas = abrir("/entrar?volta=//golpe.com");
    await preencher("ana.ramos@ufrpe.br", "Senha@123");
    await screen.findByText("Painel de Ana Clara Ramos");
    expect(rotas.state.location.pathname).toBe("/painel");
  });

  it("mostra a recusa da API e oferece reenviar a confirmação de e-mail", async () => {
    fetchFalso.mockImplementation((pedido) =>
      pedido.url.endsWith("/auth/login")
        ? json({ detail: "Confirme seu e-mail antes de entrar." }, 403)
        : json({ mensagem: "ok" }),
    );
    abrir("/entrar");
    await preencher("ana.ramos@ufrpe.br", "Senha@123");

    expect(await screen.findByRole("alert")).toHaveTextContent("Confirme seu e-mail antes de entrar.");
    await userEvent.click(screen.getByRole("button", { name: "Reenviar o link de confirmação" }));
    expect(await screen.findByText(/Enviamos um novo link para ana.ramos@ufrpe.br/)).toBeInTheDocument();
    expect(localStorage.getItem("unidraft.sessao")).toBeNull();
  });
});
