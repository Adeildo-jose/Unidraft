import { lazy } from "react";
import { useSessao } from "../sessao/Sessao";

const PainelAtleta = lazy(() => import("./atleta/PainelAtleta").then((m) => ({ default: m.PainelAtleta })));
const PainelTecnico = lazy(() => import("./tecnico/PainelTecnico").then((m) => ({ default: m.PainelTecnico })));
const PainelCoordenacao = lazy(() =>
  import("./coordenacao/PainelCoordenacao").then((m) => ({ default: m.PainelCoordenacao })),
);

/** Cada função tem o seu painel. */
export function Painel() {
  const { usuario } = useSessao();
  if (usuario?.funcao === "Técnico") return <PainelTecnico />;
  if (usuario?.funcao === "Coordenação") return <PainelCoordenacao />;
  return <PainelAtleta />;
}
