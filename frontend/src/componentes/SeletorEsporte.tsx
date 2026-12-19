import type { SelectHTMLAttributes } from "react";
import { useEsportes } from "../api/consultas";
import { classeEntrada } from "./Campo";

/** Lista de esportes da UFRPE, agrupada em coletivos e individuais. */
export function SeletorEsporte({
  vazio = "Escolha o esporte",
  ...resto
}: SelectHTMLAttributes<HTMLSelectElement> & { vazio?: string }) {
  const { data } = useEsportes();
  return (
    <select {...resto} className={`${classeEntrada} ${resto.className ?? ""}`}>
      <option value="">{vazio}</option>
      {data && (
        <>
          <optgroup label="Coletivos">
            {data.coletivos.map((esporte) => (
              <option key={esporte}>{esporte}</option>
            ))}
          </optgroup>
          <optgroup label="Individuais">
            {data.individuais.map((esporte) => (
              <option key={esporte}>{esporte}</option>
            ))}
          </optgroup>
        </>
      )}
    </select>
  );
}
