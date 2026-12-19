import { useQuery } from "@tanstack/react-query";
import { api, dados, type ErroApi, type ModalidadeSeletiva, type StatusConta } from "./cliente";

// Todo erro das consultas e mutações é um ErroApi (com status e mensagem pronta).
declare module "@tanstack/react-query" {
  interface Register {
    defaultError: ErroApi;
  }
}

/** Chaves das consultas: invalidar uma chave atualiza todas as telas que a usam. */
export const chaves = {
  eu: ["eu"] as const,
  esportes: ["esportes"] as const,
  seletivas: ["seletivas"] as const,
  abertas: (filtros: FiltrosVitrine) => ["seletivas", "abertas", filtros] as const,
  seletiva: (id: number) => ["seletivas", id] as const,
  inscricoes: (id: number) => ["seletivas", id, "inscricoes"] as const,
  ranking: (id: number) => ["seletivas", id, "ranking"] as const,
  minhasInscricoes: ["seletivas", "minhas-inscricoes"] as const,
  disponiveis: ["seletivas", "disponiveis"] as const,
  minhasSeletivas: ["seletivas", "minhas"] as const,
  tecnicos: (status?: StatusConta) => ["coordenacao", "tecnicos", status ?? "todos"] as const,
  painel: ["coordenacao", "painel"] as const,
};

export type FiltrosVitrine = {
  esporte?: string;
  modalidade?: ModalidadeSeletiva;
  busca?: string;
};

export function useEsportes() {
  return useQuery({
    queryKey: chaves.esportes,
    queryFn: () => dados(api.GET("/esportes")),
    staleTime: Infinity,
  });
}

export function useSeletivasAbertas(filtros: FiltrosVitrine = {}) {
  return useQuery({
    queryKey: chaves.abertas(filtros),
    queryFn: () => dados(api.GET("/seletivas", { params: { query: filtros } })),
  });
}

export function useSeletiva(id: number) {
  return useQuery({
    queryKey: chaves.seletiva(id),
    queryFn: () =>
      dados(api.GET("/seletivas/{id_seletiva}", { params: { path: { id_seletiva: id } } })),
  });
}

export function useMinhasInscricoes(ativo = true) {
  return useQuery({
    queryKey: chaves.minhasInscricoes,
    queryFn: () => dados(api.GET("/me/inscricoes")),
    enabled: ativo,
  });
}

export function useSeletivasDisponiveis(ativo = true) {
  return useQuery({
    queryKey: chaves.disponiveis,
    queryFn: () => dados(api.GET("/me/seletivas-disponiveis")),
    enabled: ativo,
    retry: false,
  });
}

export function useMinhasSeletivas() {
  return useQuery({
    queryKey: chaves.minhasSeletivas,
    queryFn: () => dados(api.GET("/me/seletivas")),
  });
}

export function useInscricoesDaSeletiva(id: number) {
  return useQuery({
    queryKey: chaves.inscricoes(id),
    queryFn: () =>
      dados(
        api.GET("/seletivas/{id_seletiva}/inscricoes", { params: { path: { id_seletiva: id } } }),
      ),
  });
}

export function useRanking(id: number, ativo: boolean) {
  return useQuery({
    queryKey: chaves.ranking(id),
    queryFn: () =>
      dados(api.GET("/seletivas/{id_seletiva}/ranking", { params: { path: { id_seletiva: id } } })),
    enabled: ativo,
  });
}

export function useTecnicos(status?: StatusConta) {
  return useQuery({
    queryKey: chaves.tecnicos(status),
    queryFn: () =>
      dados(api.GET("/coordenacao/tecnicos", { params: { query: status ? { status } : {} } })),
  });
}

export function usePainel() {
  return useQuery({
    queryKey: chaves.painel,
    queryFn: () => dados(api.GET("/coordenacao/painel")),
  });
}
