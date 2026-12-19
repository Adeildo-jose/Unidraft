import { Link } from "react-router";
import type { SeletivaDoAtleta } from "../../api/cliente";
import { useMinhasInscricoes, useSeletivasDisponiveis } from "../../api/consultas";
import { Aviso, Carregando, Vazio } from "../../componentes/Avisos";
import { BotaoLink } from "../../componentes/Botao";
import { LinhaSeletiva } from "../../componentes/LinhaSeletiva";
import { Pagina } from "../../componentes/Moldura";
import { useSessao } from "../../sessao/Sessao";
import { RESULTADO } from "../../util/rotulos";

function MinhaSituacao({ seletiva }: { seletiva: SeletivaDoAtleta }) {
  const minha = seletiva.minha_inscricao;
  if (!minha) return null;
  if (seletiva.situacao === "cancelada")
    return <p className="text-sm font-medium text-alerta">A seletiva foi cancelada pelo técnico.</p>;
  if (minha.resultado)
    return (
      <p className="text-sm">
        Resultado: <strong>{RESULTADO[minha.resultado]}</strong>
        {minha.media != null && <span className="text-grafite">, média {minha.media.toLocaleString("pt-BR")}</span>}
      </p>
    );
  if (minha.status === "lista_espera")
    return (
      <p className="text-sm font-medium text-cone-escuro">Lista de espera, posição {minha.posicao_espera}</p>
    );
  if (seletiva.situacao === "em_avaliacao")
    return <p className="text-sm text-grafite">Aguardando o técnico publicar o resultado.</p>;
  return <p className="text-sm font-medium text-quadra">Inscrição confirmada</p>;
}

const ENCERRADAS = new Set(["finalizada", "cancelada", "em_avaliacao"]);

export function PainelAtleta() {
  const { usuario } = useSessao();
  const semEsporte = !usuario?.esporte;
  const inscricoes = useMinhasInscricoes();
  const disponiveis = useSeletivasDisponiveis(!semEsporte);

  const todas = inscricoes.data ?? [];
  const proximas = todas.filter((s) => !ENCERRADAS.has(s.situacao)).sort((a, b) => a.data_hora.localeCompare(b.data_hora));
  const historico = todas.filter((s) => ENCERRADAS.has(s.situacao));
  const inscritas = new Set(todas.map((s) => s.id));
  const novas = (disponiveis.data ?? []).filter((s) => !inscritas.has(s.id));

  return (
    <Pagina titulo={`Olá, ${usuario?.nome.split(" ")[0]}`} apoio="Suas inscrições e as seletivas abertas no seu esporte.">
      {semEsporte && (
        <div className="mb-8">
          <Aviso tipo="info">
            Escolha seu esporte no perfil para ver as seletivas feitas para você.{" "}
            <Link to="/perfil" className="font-semibold underline">Completar perfil</Link>
          </Aviso>
        </div>
      )}

      <section aria-labelledby="minhas">
        <h2 id="minhas" className="text-3xl font-bold text-quadra-escura">Suas próximas seletivas</h2>
        {inscricoes.isPending && <Carregando />}
        {inscricoes.error && <Aviso>{inscricoes.error.message}</Aviso>}
        {inscricoes.data && proximas.length === 0 && (
          <div className="mt-4">
            <Vazio
              titulo="Você ainda não está em nenhuma seletiva"
              acao={<BotaoLink to="/seletivas">Ver seletivas abertas</BotaoLink>}
            >
              Encontre uma seletiva do seu esporte e inscreva-se. Se as vagas acabaram, você entra na lista de espera.
            </Vazio>
          </div>
        )}
        {proximas.length > 0 && (
          <ul className="mt-2 border-t border-risco">
            {proximas.map((s) => (
              <LinhaSeletiva key={s.id} seletiva={s} extra={<MinhaSituacao seletiva={s} />} />
            ))}
          </ul>
        )}
      </section>

      {!semEsporte && (
        <section aria-labelledby="disponiveis" className="mt-14">
          <h2 id="disponiveis" className="text-3xl font-bold text-quadra-escura">
            Abertas em {usuario?.esporte}
          </h2>
          {disponiveis.isPending && <Carregando />}
          {disponiveis.error && <Aviso>{disponiveis.error.message}</Aviso>}
          {disponiveis.data && novas.length === 0 && (
            <p className="mt-3 text-grafite">
              Nenhuma outra seletiva de {usuario?.esporte} aberta para a sua modalidade agora.
            </p>
          )}
          {novas.length > 0 && (
            <ul className="mt-2 border-t border-risco">
              {novas.map((s) => (
                <LinhaSeletiva key={s.id} seletiva={s} />
              ))}
            </ul>
          )}
        </section>
      )}

      {historico.length > 0 && (
        <section aria-labelledby="historico" className="mt-14">
          <h2 id="historico" className="text-3xl font-bold text-quadra-escura">Histórico</h2>
          <ul className="mt-2 border-t border-risco">
            {historico.map((s) => (
              <LinhaSeletiva key={s.id} seletiva={s} extra={<MinhaSituacao seletiva={s} />} />
            ))}
          </ul>
        </section>
      )}
    </Pagina>
  );
}
