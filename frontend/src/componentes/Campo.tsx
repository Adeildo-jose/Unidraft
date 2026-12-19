import { useId, type ReactElement, type ReactNode } from "react";
import { cloneElement } from "react";

export const classeEntrada =
  "block w-full rounded-md border border-risco bg-white px-3 py-2.5 text-base text-tinta " +
  "placeholder:text-grafite/70 focus:border-quadra focus:outline-none focus:ring-2 " +
  "focus:ring-quadra/25 aria-[invalid=true]:border-alerta disabled:bg-piso";

type Props = {
  rotulo: string;
  dica?: ReactNode;
  erro?: string | null;
  opcional?: boolean;
  className?: string;
  children: ReactElement<Record<string, unknown>>;
};

/** Rótulo, campo, dica e erro ligados por id (leitores de tela anunciam tudo junto). */
export function Campo({ rotulo, dica, erro, opcional, className = "", children }: Props) {
  const id = useId();
  const idDica = dica ? `${id}-dica` : undefined;
  const idErro = erro ? `${id}-erro` : undefined;
  return (
    <div className={className}>
      <label htmlFor={id} className="mb-1.5 block text-sm font-semibold text-tinta">
        {rotulo}
        {opcional && <span className="ml-1.5 font-normal text-grafite">(opcional)</span>}
      </label>
      {cloneElement(children, {
        id,
        "aria-invalid": erro ? true : undefined,
        "aria-describedby": [idDica, idErro].filter(Boolean).join(" ") || undefined,
      })}
      {dica && (
        <p id={idDica} className="mt-1.5 text-sm text-grafite">
          {dica}
        </p>
      )}
      {erro && (
        <p id={idErro} className="mt-1.5 text-sm font-medium text-alerta">
          {erro}
        </p>
      )}
    </div>
  );
}
