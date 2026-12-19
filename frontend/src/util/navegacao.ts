/** Só aceita voltar para um caminho deste site (evita redirecionamento para outro domínio). */
export function destinoSeguro(volta: string | null, padrao = "/painel"): string {
  if (!volta || !volta.startsWith("/") || volta.startsWith("//") || volta.startsWith("/\\")) return padrao;
  return volta;
}
