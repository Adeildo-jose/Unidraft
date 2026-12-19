import { Link } from "react-router";
import type { Seletiva } from "../api/cliente";
import { prazoRestante } from "../util/datas";
import { DataPlaca } from "./DataPlaca";
import { EtiquetaSituacao } from "./EtiquetaSituacao";
import { MedidorVagas } from "./MedidorVagas";

const JA_ACONTECEU = new Set(["em_avaliacao", "finalizada", "cancelada"]);

/** Uma seletiva como uma linha da súmula: data, o que é, onde, e quantas vagas restam. */
export function LinhaSeletiva({
  seletiva,
  para = `/seletivas/${seletiva.id}`,
  extra,
}: {
  seletiva: Seletiva;
  para?: string;
  extra?: React.ReactNode;
}) {
  const prazo = seletiva.situacao === "aberta" || seletiva.situacao === "lotada"
    ? prazoRestante(seletiva.prazo_inscricao)
    : null;
  return (
    <li className="group relative grid grid-cols-[4rem_1fr] gap-x-5 gap-y-3 border-b border-risco py-5 sm:grid-cols-[4rem_1fr_15rem] sm:items-center">
      <DataPlaca iso={seletiva.data_hora} />
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          <h3 className="font-sans text-lg font-semibold leading-snug text-tinta">
            <Link to={para} className="after:absolute after:inset-0 group-hover:text-quadra">
              {seletiva.titulo}
            </Link>
          </h3>
          {seletiva.situacao !== "aberta" && <EtiquetaSituacao situacao={seletiva.situacao} />}
        </div>
        <p className="mt-0.5 text-grafite">
          {seletiva.esporte}, {seletiva.modalidade.toLowerCase()}. {seletiva.local}
        </p>
        {prazo && <p className="mt-0.5 text-sm text-grafite">{prazo}</p>}
        {extra && <div className="relative z-[1] mt-2">{extra}</div>}
      </div>
      {/* Vagas só importam enquanto a seletiva não aconteceu. */}
      {!JA_ACONTECEU.has(seletiva.situacao) && (
        <div className="col-start-2 sm:col-start-3">
          <MedidorVagas confirmados={seletiva.confirmados} limite={seletiva.limite} emEspera={seletiva.em_espera} />
        </div>
      )}
    </li>
  );
}
