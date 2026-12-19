import type { Resultado, Situacao, StatusConta } from "../api/cliente";

export const SITUACAO: Record<Situacao, string> = {
  aberta: "Inscrições abertas",
  lotada: "Vagas esgotadas: lista de espera",
  inscricoes_encerradas: "Inscrições encerradas",
  em_avaliacao: "Em avaliação",
  finalizada: "Resultado publicado",
  cancelada: "Cancelada",
};

export const RESULTADO: Record<Resultado, string> = {
  aprovado: "Aprovado(a)",
  suplente: "Suplente",
  reprovado: "Não aprovado(a)",
  ausente: "Ausente",
};

export const STATUS_CONTA: Record<StatusConta, string> = {
  ativa: "Aprovado",
  pendente: "Aguardando aprovação",
  recusada: "Recusado",
};

export function plural(n: number, singular: string, pluralForma = `${singular}s`): string {
  return `${n} ${n === 1 ? singular : pluralForma}`;
}
