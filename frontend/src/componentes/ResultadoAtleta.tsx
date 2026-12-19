import type { MinhaInscricao } from "../api/cliente";
import { RESULTADO } from "../util/rotulos";

const COR = {
  aprovado: "bg-quadra text-white",
  suplente: "bg-[#fff1c2] text-suplente",
  reprovado: "bg-[#e4e8e6] text-tinta",
  ausente: "bg-[#e4e8e6] text-grafite",
} as const;

/** O resultado publicado, com a nota em cada critério. */
export function ResultadoAtleta({ inscricao }: { inscricao: MinhaInscricao }) {
  if (!inscricao.resultado) return null;
  const notas = Object.entries(inscricao.notas ?? {});
  return (
    <div className="rounded-lg border border-risco bg-white p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="font-semibold">Seu resultado</p>
        <span className={`rounded-full px-3 py-1 text-sm font-semibold ${COR[inscricao.resultado]}`}>
          {RESULTADO[inscricao.resultado]}
        </span>
      </div>
      {notas.length > 0 && (
        <dl className="mt-4 divide-y divide-risco border-y border-risco">
          {notas.map(([criterio, nota]) => (
            <div key={criterio} className="flex items-center justify-between py-2">
              <dt className="text-grafite">{criterio}</dt>
              <dd className="numeros text-xl font-bold">{nota.toLocaleString("pt-BR")}</dd>
            </div>
          ))}
          {inscricao.media != null && (
            <div className="flex items-center justify-between py-2">
              <dt className="font-semibold">Média</dt>
              <dd className="numeros text-2xl font-extrabold text-quadra">{inscricao.media.toLocaleString("pt-BR")}</dd>
            </div>
          )}
        </dl>
      )}
      {inscricao.observacao && (
        <blockquote className="mt-4 border-l-4 border-quadra pl-3 text-grafite">{inscricao.observacao}</blockquote>
      )}
    </div>
  );
}
