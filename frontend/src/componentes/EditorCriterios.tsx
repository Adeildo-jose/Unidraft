import { useState, type KeyboardEvent } from "react";
import { Botao } from "./Botao";
import { classeEntrada } from "./Campo";

/** Lista editável de critérios de avaliação (até 10). */
export function EditorCriterios({ valor, onChange, id }: { valor: string[]; onChange: (lista: string[]) => void; id?: string }) {
  const [novo, setNovo] = useState("");
  const limpo = novo.trim();
  const repetido = valor.some((c) => c.toLowerCase() === limpo.toLowerCase());
  const podeAdicionar = limpo.length >= 2 && !repetido && valor.length < 10;

  function adicionar() {
    if (!podeAdicionar) return;
    onChange([...valor, limpo]);
    setNovo("");
  }

  function aoTeclar(evento: KeyboardEvent<HTMLInputElement>) {
    if (evento.key === "Enter") {
      evento.preventDefault();
      adicionar();
    }
  }

  return (
    <div>
      {valor.length > 0 && (
        <ul className="mb-3 flex flex-wrap gap-2">
          {valor.map((criterio) => (
            <li key={criterio} className="inline-flex items-center gap-1 rounded-full bg-quadra-clara py-1 pl-3 pr-1 font-medium text-quadra-escura">
              {criterio}
              <button
                type="button"
                onClick={() => onChange(valor.filter((c) => c !== criterio))}
                className="rounded-full px-2 text-quadra-escura/70 hover:bg-white hover:text-alerta"
                aria-label={`Remover ${criterio}`}
              >
                ×
              </button>
            </li>
          ))}
        </ul>
      )}
      <div className="flex gap-2">
        <input
          id={id}
          value={novo}
          maxLength={50}
          onChange={(e) => setNovo(e.target.value)}
          onKeyDown={aoTeclar}
          placeholder={valor.length ? "Outro critério" : "Ex.: Técnica"}
          className={classeEntrada}
          disabled={valor.length >= 10}
        />
        <Botao variante="contorno" onClick={adicionar} disabled={!podeAdicionar}>
          Adicionar
        </Botao>
      </div>
      {repetido && limpo && <p className="mt-1.5 text-sm text-alerta">Esse critério já está na lista.</p>}
    </div>
  );
}
