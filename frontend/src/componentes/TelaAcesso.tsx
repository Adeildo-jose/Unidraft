import type { ReactNode } from "react";

/** Telas de entrar, cadastrar e recuperar senha: um formulário só, sem distrações. */
export function TelaAcesso({ titulo, apoio, children, rodape }: {
  titulo: string;
  apoio?: ReactNode;
  children: ReactNode;
  rodape?: ReactNode;
}) {
  return (
    <div className="mx-auto max-w-lg px-5 pt-12 sm:pt-16">
      <h1 className="text-4xl font-extrabold text-quadra-escura sm:text-5xl">{titulo}</h1>
      {apoio && <p className="mt-2 text-lg text-grafite">{apoio}</p>}
      <div className="mt-8 rounded-xl bg-white p-6 sm:p-8">{children}</div>
      {rodape && <div className="mt-6 text-grafite">{rodape}</div>}
    </div>
  );
}
