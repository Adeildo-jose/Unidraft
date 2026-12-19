import { useState, type InputHTMLAttributes } from "react";
import { REGRAS_SENHA } from "../util/senha";
import { classeEntrada } from "./Campo";

/** Campo de senha com botão para mostrar o que foi digitado. */
export function EntradaSenha(props: InputHTMLAttributes<HTMLInputElement>) {
  const [visivel, setVisivel] = useState(false);
  return (
    <div className="relative">
      <input {...props} type={visivel ? "text" : "password"} className={`${classeEntrada} pr-20`} />
      <button
        type="button"
        onClick={() => setVisivel((valor) => !valor)}
        className="absolute inset-y-1 right-1 rounded px-3 text-sm font-semibold text-quadra hover:bg-quadra-clara/60"
        aria-label={visivel ? "Esconder senha" : "Mostrar senha"}
      >
        {visivel ? "Esconder" : "Mostrar"}
      </button>
    </div>
  );
}

/** Lista das regras, marcando as cumpridas enquanto a pessoa digita. */
export function RegrasSenha({ senha }: { senha: string }) {
  return (
    <ul className="mt-2 grid gap-1 text-sm sm:grid-cols-2" aria-label="Regras da senha">
      {REGRAS_SENHA.map((regra) => {
        const ok = regra.ok(senha);
        return (
          <li key={regra.texto} className={`flex items-center gap-2 ${ok ? "text-quadra" : "text-grafite"}`}>
            <span
              aria-hidden="true"
              className={`inline-block size-2.5 rounded-full ${ok ? "bg-quadra" : "border border-grafite/60"}`}
            />
            {regra.texto}
            <span className="sr-only">{ok ? "(cumprida)" : "(pendente)"}</span>
          </li>
        );
      })}
    </ul>
  );
}
