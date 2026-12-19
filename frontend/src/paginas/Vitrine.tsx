import { useEffect, useState } from "react";
import { useSearchParams } from "react-router";
import type { ModalidadeSeletiva } from "../api/cliente";
import { useSeletivasAbertas } from "../api/consultas";
import { Aviso, Carregando, Vazio } from "../componentes/Avisos";
import { Botao } from "../componentes/Botao";
import { Campo, classeEntrada } from "../componentes/Campo";
import { LinhaSeletiva } from "../componentes/LinhaSeletiva";
import { Pagina } from "../componentes/Moldura";
import { SeletorEsporte } from "../componentes/SeletorEsporte";
import { plural } from "../util/rotulos";

export function Vitrine() {
  const [parametros, setParametros] = useSearchParams();
  const esporte = parametros.get("esporte") ?? "";
  const modalidade = (parametros.get("modalidade") ?? "") as ModalidadeSeletiva | "";
  const busca = parametros.get("busca") ?? "";
  const [texto, setTexto] = useState(busca);

  function alterar(nome: string, valor: string) {
    setParametros(
      (atuais) => {
        const novos = new URLSearchParams(atuais);
        if (valor) novos.set(nome, valor);
        else novos.delete(nome);
        return novos;
      },
      { replace: true },
    );
  }

  // A busca por texto espera a pessoa parar de digitar.
  useEffect(() => {
    if (texto === busca) return;
    const espera = setTimeout(() => alterar("busca", texto.trim()), 350);
    return () => clearTimeout(espera);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [texto]);

  const { data, isPending, error } = useSeletivasAbertas({
    esporte: esporte || undefined,
    modalidade: modalidade || undefined,
    busca: busca || undefined,
  });
  const filtrando = Boolean(esporte || modalidade || busca);

  return (
    <Pagina titulo="Seletivas abertas" apoio="Todas as seletivas futuras das equipes da UFRPE, da mais próxima para a mais distante.">
      <form
        role="search"
        onSubmit={(evento) => {
          evento.preventDefault();
          alterar("busca", texto.trim());
        }}
        className="grid gap-4 rounded-lg bg-white p-4 sm:grid-cols-[1fr_14rem_11rem] sm:p-5"
      >
        <Campo rotulo="Buscar">
          <input
            type="search"
            value={texto}
            onChange={(evento) => setTexto(evento.target.value)}
            placeholder="Título, local ou descrição"
            className={classeEntrada}
          />
        </Campo>
        <Campo rotulo="Esporte">
          <SeletorEsporte vazio="Todos" value={esporte} onChange={(evento) => alterar("esporte", evento.target.value)} />
        </Campo>
        <Campo rotulo="Modalidade">
          <select value={modalidade} onChange={(evento) => alterar("modalidade", evento.target.value)} className={classeEntrada}>
            <option value="">Todas</option>
            <option>Masculino</option>
            <option>Feminino</option>
            <option>Misto</option>
          </select>
        </Campo>
      </form>

      <div className="mt-8" aria-live="polite">
        {isPending && <Carregando texto="Carregando as seletivas…" />}
        {error && <Aviso>{error.message}</Aviso>}
        {data && data.length > 0 && (
          <p className="mb-2 text-sm text-grafite">{plural(data.length, "seletiva encontrada", "seletivas encontradas")}</p>
        )}
        {data && data.length === 0 && (
          <Vazio
            titulo={filtrando ? "Nenhuma seletiva com esses filtros" : "Nenhuma seletiva aberta no momento"}
            acao={
              filtrando && (
                <Botao
                  variante="contorno"
                  onClick={() => {
                    setTexto("");
                    setParametros({}, { replace: true });
                  }}
                >
                  Limpar filtros
                </Botao>
              )
            }
          >
            {filtrando
              ? "Tente outro esporte ou modalidade, ou apague a busca."
              : "Quando um técnico publicar uma seletiva, ela aparece aqui."}
          </Vazio>
        )}
        {data && data.length > 0 && (
          <ul className="border-t border-risco">
            {data.map((seletiva) => (
              <LinhaSeletiva key={seletiva.id} seletiva={seletiva} />
            ))}
          </ul>
        )}
      </div>
    </Pagina>
  );
}
