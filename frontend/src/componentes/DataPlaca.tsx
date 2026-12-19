import { partesDaData } from "../util/datas";

/** A data como numa placa de ginásio: dia grande, mês e o horário embaixo. */
export function DataPlaca({ iso, clara = false }: { iso: string; clara?: boolean }) {
  const { dia, mes, semana, hora } = partesDaData(iso);
  return (
    <time
      dateTime={iso}
      className={`flex w-16 shrink-0 flex-col items-start leading-none ${clara ? "text-white" : "text-quadra-escura"}`}
    >
      <span className="numeros text-4xl font-extrabold">{dia}</span>
      <span className="font-placa text-lg font-bold">{mes}</span>
      <span className={`mt-1 text-xs ${clara ? "text-white/75" : "text-grafite"}`}>
        {semana}, {hora}
      </span>
    </time>
  );
}
