import type { ReactNode } from "react";

export function Aviso({
  tipo = "erro",
  children,
}: {
  tipo?: "erro" | "sucesso" | "info";
  children: ReactNode;
}) {
  const estilos = {
    erro: "border-alerta/30 bg-[#fdf1ef] text-alerta",
    sucesso: "border-quadra/30 bg-quadra-clara/50 text-quadra-escura",
    info: "border-risco bg-white text-tinta",
  };
  return (
    <div
      role={tipo === "erro" ? "alert" : "status"}
      className={`rounded-md border px-4 py-3 text-sm font-medium ${estilos[tipo]}`}
    >
      {children}
    </div>
  );
}

export function Carregando({ texto = "Carregando…" }: { texto?: string }) {
  return (
    <div role="status" className="flex items-center gap-3 py-10 text-grafite">
      <span className="size-5 animate-spin rounded-full border-2 border-quadra border-r-transparent motion-reduce:animate-none" />
      {texto}
    </div>
  );
}

/** Tela vazia é um convite para agir: diz o que falta e oferece o próximo passo. */
export function Vazio({ titulo, children, acao }: { titulo: string; children?: ReactNode; acao?: ReactNode }) {
  return (
    <div className="rounded-lg border-2 border-dashed border-risco px-6 py-10">
      <h3 className="text-2xl font-bold text-quadra-escura">{titulo}</h3>
      {children && <p className="mt-2 max-w-prose text-grafite">{children}</p>}
      {acao && <div className="mt-5">{acao}</div>}
    </div>
  );
}
