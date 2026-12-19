import type { Situacao } from "../api/cliente";
import { SITUACAO } from "../util/rotulos";

const ESTILO: Record<Situacao, string> = {
  aberta: "bg-quadra-clara text-quadra-escura",
  lotada: "bg-[#ffe6d6] text-cone-escuro",
  inscricoes_encerradas: "bg-[#e4e8e6] text-grafite",
  em_avaliacao: "bg-[#fff1c2] text-suplente",
  finalizada: "bg-quadra text-white",
  cancelada: "bg-[#f6dcd8] text-alerta",
};

export function EtiquetaSituacao({ situacao }: { situacao: Situacao }) {
  return (
    <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${ESTILO[situacao]}`}>
      {SITUACAO[situacao]}
    </span>
  );
}
