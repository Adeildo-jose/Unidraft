import type { ButtonHTMLAttributes, ReactNode } from "react";
import { Link, type LinkProps } from "react-router";

type Variante = "principal" | "quadra" | "contorno" | "discreto" | "perigo" | "linha";

const BASE =
  "inline-flex items-center justify-center gap-2 rounded-md font-semibold transition-colors " +
  "disabled:cursor-not-allowed disabled:opacity-50";

const VARIANTES: Record<Variante, string> = {
  // Laranja do cone: a ação principal de cada tela.
  principal: "bg-cone text-tinta hover:bg-[#ff8445] active:bg-cone-escuro active:text-white",
  quadra: "bg-quadra text-white hover:bg-quadra-escura",
  contorno: "border border-risco bg-white text-tinta hover:border-quadra hover:text-quadra",
  discreto: "text-quadra hover:bg-quadra-clara/60",
  perigo: "border border-alerta/40 bg-white text-alerta hover:bg-alerta hover:text-white",
  // Para fundos verdes: contorno em tinta branca.
  linha: "border-2 border-white/80 text-white hover:bg-white hover:text-quadra-escura",
};

const TAMANHOS = { normal: "h-11 px-5 text-base", pequeno: "h-9 px-3.5 text-sm" };

type Comum = { variante?: Variante; tamanho?: keyof typeof TAMANHOS; className?: string };

export function classeBotao({ variante = "principal", tamanho = "normal", className = "" }: Comum) {
  return `${BASE} ${VARIANTES[variante]} ${TAMANHOS[tamanho]} ${className}`;
}

export function Botao({
  variante,
  tamanho,
  className,
  carregando,
  children,
  ...resto
}: Comum & ButtonHTMLAttributes<HTMLButtonElement> & { carregando?: boolean; children: ReactNode }) {
  return (
    <button
      type="button"
      {...resto}
      disabled={resto.disabled || carregando}
      aria-busy={carregando || undefined}
      className={classeBotao({ variante, tamanho, className })}
    >
      {carregando && (
        <span className="size-4 animate-spin rounded-full border-2 border-current border-r-transparent motion-reduce:animate-none" />
      )}
      {children}
    </button>
  );
}

export function BotaoLink({ variante, tamanho, className, ...resto }: Comum & LinkProps) {
  return <Link {...resto} className={classeBotao({ variante, tamanho, className })} />;
}
