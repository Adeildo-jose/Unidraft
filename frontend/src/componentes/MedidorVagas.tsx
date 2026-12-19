import { plural } from "../util/rotulos";

type Props = { confirmados: number; limite: number; emEspera: number; claro?: boolean };

/** Vagas como uma faixa pintada no piso: o trecho cheio são as vagas ocupadas. */
export function MedidorVagas({ confirmados, limite, emEspera, claro = false }: Props) {
  const ocupacao = Math.min(confirmados / limite, 1);
  const lotada = confirmados >= limite;
  const restantes = Math.max(limite - confirmados, 0);
  const texto = lotada
    ? emEspera > 0
      ? `Vagas esgotadas, ${plural(emEspera, "pessoa", "pessoas")} na espera`
      : "Vagas esgotadas"
    : `${plural(restantes, "vaga restante", "vagas restantes")} de ${limite}`;

  return (
    <div className="min-w-0">
      <div
        role="meter"
        aria-label="Vagas preenchidas"
        aria-valuemin={0}
        aria-valuemax={limite}
        aria-valuenow={confirmados}
        aria-valuetext={texto}
        className={`h-1.5 w-full overflow-hidden rounded-full ${claro ? "bg-white/25" : "bg-risco"}`}
      >
        <div
          className={`h-full rounded-full ${lotada ? "bg-cone" : claro ? "bg-white" : "bg-quadra"}`}
          style={{ width: `${Math.max(ocupacao * 100, confirmados > 0 ? 4 : 0)}%` }}
        />
      </div>
      <p className={`mt-1.5 text-sm ${claro ? "text-white/85" : lotada ? "font-medium text-cone-escuro" : "text-grafite"}`}>
        {texto}
      </p>
    </div>
  );
}
