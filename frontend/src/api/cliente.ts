import createClient from "openapi-fetch";
import type { components, paths } from "./esquema";

type S = components["schemas"];
export type Usuario = S["UsuarioSaida"];
export type Seletiva = S["SeletivaSaida"];
export type SeletivaDoAtleta = S["SeletivaAtletaSaida"];
export type MinhaInscricao = S["MinhaInscricaoSaida"];
export type InscricaoDoTecnico = S["InscricaoTecnicoSaida"];
export type PosicaoRanking = S["PosicaoRanking"];
export type Painel = S["PainelSaida"];
export type Situacao = S["Situacao"];
export type Resultado = S["Resultado"];
export type Modalidade = S["Modalidade"];
export type ModalidadeSeletiva = S["ModalidadeSeletiva"];
export type StatusConta = S["StatusConta"];
export type NovaSeletiva = S["SeletivaEntrada"];
export type AlteracaoSeletiva = S["SeletivaAtualizacao"];
export type AlteracaoPerfil = S["AtualizarPerfilEntrada"];

export const BASE_API: string = import.meta.env.VITE_API_URL ?? "/api";

/** Erro de uma chamada à API, com a mensagem pronta para mostrar na tela. */
export class ErroApi extends Error {
  readonly status: number;
  constructor(status: number, mensagem: string) {
    super(mensagem);
    this.name = "ErroApi";
    this.status = status;
  }
}

const MENSAGEM_POR_STATUS: Record<number, string> = {
  401: "Sua sessão terminou. Entre de novo para continuar.",
  403: "Você não tem permissão para fazer isso.",
  404: "Não encontramos o que você procurava.",
  422: "Confira os dados informados.",
};

/** A API responde {"detail": "mensagem"} ou, em erros de formato, {"detail": [{msg, loc}]}. */
export function mensagemDoErro(corpo: unknown, status: number): string {
  const detalhe = (corpo as { detail?: unknown } | undefined)?.detail;
  if (typeof detalhe === "string") return detalhe;
  if (Array.isArray(detalhe) && detalhe.length > 0) {
    const campos = detalhe
      .map((item) => (item as { loc?: unknown[] }).loc?.at(-1))
      .filter((campo): campo is string => typeof campo === "string");
    if (campos.length > 0) return `Confira o campo ${[...new Set(campos)].join(", ")}.`;
  }
  return MENSAGEM_POR_STATUS[status] ?? "Algo deu errado no servidor. Tente de novo em instantes.";
}

// ---------------------------------------------------------------- sessão

let tokenAtual: string | null = null;
let aoExpirarSessao: () => void = () => {};

export function definirToken(token: string | null): void {
  tokenAtual = token;
}

export function aoExpirar(callback: () => void): void {
  aoExpirarSessao = callback;
}

// ----------------------------------------------------------------- cliente

export const api = createClient<paths>({ baseUrl: BASE_API });

api.use({
  onRequest({ request }) {
    if (tokenAtual) request.headers.set("Authorization", `Bearer ${tokenAtual}`);
    return request;
  },
  onResponse({ request, response }) {
    if (response.status === 401 && request.headers.has("Authorization")) aoExpirarSessao();
    return response;
  },
});

type Resposta<T> = { data?: T; error?: unknown; response: Response };

/** Espera a chamada e devolve os dados, ou lança ErroApi com uma mensagem legível. */
export async function dados<T>(chamada: Promise<Resposta<T>>): Promise<T> {
  let resposta: Resposta<T>;
  try {
    resposta = await chamada;
  } catch {
    throw new ErroApi(0, "Não foi possível falar com o servidor. Verifique sua conexão.");
  }
  const { data, error, response } = resposta;
  if (!response.ok) throw new ErroApi(response.status, mensagemDoErro(error, response.status));
  return data as T;
}

/** Baixa um arquivo protegido (ex.: o CSV das inscrições) e oferece para salvar. */
export async function baixarArquivo(caminho: string, nomeArquivo: string): Promise<void> {
  const resposta = await fetch(`${BASE_API}${caminho}`, {
    headers: tokenAtual ? { Authorization: `Bearer ${tokenAtual}` } : {},
  }).catch(() => {
    throw new ErroApi(0, "Não foi possível falar com o servidor. Verifique sua conexão.");
  });
  if (!resposta.ok) {
    const corpo = await resposta.json().catch(() => undefined);
    throw new ErroApi(resposta.status, mensagemDoErro(corpo, resposta.status));
  }
  const url = URL.createObjectURL(await resposta.blob());
  const link = Object.assign(document.createElement("a"), { href: url, download: nomeArquivo });
  link.click();
  URL.revokeObjectURL(url);
}
