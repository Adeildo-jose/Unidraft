import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { api, dados, type Painel, type StatusConta, type Usuario } from "../../api/cliente";
import { usePainel, useTecnicos } from "../../api/consultas";
import { Aviso, Carregando, Vazio } from "../../componentes/Avisos";
import { Botao } from "../../componentes/Botao";
import { Pagina } from "../../componentes/Moldura";
import { STATUS_CONTA } from "../../util/rotulos";

function porcentagem(taxa: number | null | undefined): string {
  return taxa == null ? "–" : `${Math.round(taxa * 100)}%`;
}

/** Os números gerais num placar: cada casa separada por uma linha pintada. */
function Placar({ painel }: { painel: Painel }) {
  const casas = [
    { valor: painel.atletas, rotulo: "atletas cadastrados" },
    { valor: painel.seletivas.aberta ?? 0, rotulo: "seletivas abertas" },
    { valor: painel.inscricoes_confirmadas, rotulo: "inscrições confirmadas" },
    { valor: porcentagem(painel.taxa_presenca), rotulo: "de presença" },
    { valor: porcentagem(painel.taxa_aprovacao), rotulo: "de aprovação entre os presentes" },
  ];
  return (
    <dl className="grid grid-cols-2 gap-0.5 overflow-hidden rounded-xl bg-white/40 text-white sm:grid-cols-3 lg:grid-cols-5">
      {casas.map((casa) => (
        <div key={casa.rotulo} className="flex flex-col-reverse justify-end bg-quadra px-5 py-5 last:col-span-2 sm:last:col-span-1">
          <dt className="mt-2 text-sm text-white/80">{casa.rotulo}</dt>
          <dd className="numeros text-5xl font-extrabold leading-none">{casa.valor}</dd>
        </div>
      ))}
    </dl>
  );
}

function PorEsporte({ painel }: { painel: Painel }) {
  const maximo = Math.max(1, ...painel.por_esporte.map((e) => e.inscricoes));
  if (painel.por_esporte.length === 0)
    return <p className="mt-3 text-grafite">Nenhuma seletiva publicada ainda.</p>;
  return (
    <ul className="mt-4 space-y-4">
      {painel.por_esporte.map((e) => (
        <li key={e.esporte}>
          <div className="flex items-baseline justify-between gap-4">
            <span className="font-semibold">{e.esporte}</span>
            <span className="text-sm text-grafite">
              {e.seletivas} {e.seletivas === 1 ? "seletiva" : "seletivas"}, {e.inscricoes}{" "}
              {e.inscricoes === 1 ? "inscrição" : "inscrições"}
            </span>
          </div>
          <div className="mt-1.5 h-1.5 rounded-full bg-risco">
            <div className="h-full rounded-full bg-quadra" style={{ width: `${(e.inscricoes / maximo) * 100}%` }} />
          </div>
        </li>
      ))}
    </ul>
  );
}

function Resumo({ painel }: { painel: Painel }) {
  const linhas = [
    ["Técnicos aprovados", painel.tecnicos_ativos],
    ["Técnicos aguardando aprovação", painel.tecnicos_pendentes],
    ["Seletivas finalizadas", painel.seletivas.finalizada ?? 0],
    ["Seletivas canceladas", painel.seletivas.cancelada ?? 0],
    ["Atletas na lista de espera", painel.inscricoes_em_espera],
    ["Aprovados", painel.resultados.aprovado ?? 0],
    ["Suplentes", painel.resultados.suplente ?? 0],
  ] as const;
  return (
    <dl className="mt-4 divide-y divide-risco border-y border-risco">
      {linhas.map(([rotulo, valor]) => (
        <div key={rotulo} className="flex items-center justify-between py-2.5">
          <dt className="text-grafite">{rotulo}</dt>
          <dd className="numeros text-2xl font-bold">{valor}</dd>
        </div>
      ))}
    </dl>
  );
}

function LinhaTecnico({ tecnico }: { tecnico: Usuario }) {
  const cliente = useQueryClient();
  const caminho = { params: { path: { id_tecnico: tecnico.id } } };
  const aoConcluir = () => cliente.invalidateQueries({ queryKey: ["coordenacao"] });
  const aprovar = useMutation({
    mutationFn: () => dados(api.POST("/coordenacao/tecnicos/{id_tecnico}/aprovacao", caminho)),
    onSuccess: aoConcluir,
  });
  const recusar = useMutation({
    mutationFn: () => dados(api.POST("/coordenacao/tecnicos/{id_tecnico}/recusa", caminho)),
    onSuccess: aoConcluir,
  });
  const erro = aprovar.error ?? recusar.error;

  return (
    <li className="border-b border-risco py-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="font-semibold">{tecnico.nome}</p>
          <p className="text-sm text-grafite">
            {tecnico.email}. {tecnico.esporte ? `${tecnico.esporte}, ${tecnico.modalidade.toLowerCase()}` : "Esporte não informado"}
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {tecnico.status !== "ativa" && (
            <Botao variante="quadra" tamanho="pequeno" carregando={aprovar.isPending} onClick={() => aprovar.mutate()}>
              Aprovar
            </Botao>
          )}
          {tecnico.status === "pendente" && (
            <Botao variante="perigo" tamanho="pequeno" carregando={recusar.isPending} onClick={() => recusar.mutate()}>
              Recusar
            </Botao>
          )}
          {tecnico.status !== "pendente" && (
            <span className={`text-sm font-medium ${tecnico.status === "ativa" ? "text-quadra" : "text-alerta"}`}>
              {STATUS_CONTA[tecnico.status]}
            </span>
          )}
        </div>
      </div>
      {erro && (
        <div className="mt-3">
          <Aviso>{erro.message}</Aviso>
        </div>
      )}
    </li>
  );
}

const FILTROS: { valor: StatusConta | undefined; texto: string }[] = [
  { valor: "pendente", texto: "Aguardando" },
  { valor: "ativa", texto: "Aprovados" },
  { valor: "recusada", texto: "Recusados" },
  { valor: undefined, texto: "Todos" },
];

function Tecnicos() {
  const [status, setStatus] = useState<StatusConta | undefined>("pendente");
  const { data, isPending, error } = useTecnicos(status);
  return (
    <section aria-labelledby="tecnicos" className="mt-14">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h2 id="tecnicos" className="text-3xl font-bold text-quadra-escura">Técnicos</h2>
          <p className="mt-1 text-grafite">Só técnicos aprovados podem publicar seletivas.</p>
        </div>
        <div role="group" aria-label="Filtrar técnicos" className="flex flex-wrap gap-1 rounded-lg bg-white p-1">
          {FILTROS.map((filtro) => (
            <button
              key={filtro.texto}
              type="button"
              aria-pressed={status === filtro.valor}
              onClick={() => setStatus(filtro.valor)}
              className="rounded-md px-3 py-1.5 text-sm font-semibold text-grafite aria-pressed:bg-quadra aria-pressed:text-white"
            >
              {filtro.texto}
            </button>
          ))}
        </div>
      </div>
      {isPending && <Carregando />}
      {error && <Aviso>{error.message}</Aviso>}
      {data && data.length === 0 && (
        <div className="mt-4">
          <Vazio titulo={status === "pendente" ? "Nenhum técnico aguardando aprovação" : "Nenhum técnico aqui"}>
            {status === "pendente" ? "Quando um técnico criar a conta, ele aparece aqui para você aprovar." : undefined}
          </Vazio>
        </div>
      )}
      {data && data.length > 0 && (
        <ul className="mt-4 border-t border-risco">
          {data.map((t) => (
            <LinhaTecnico key={t.id} tecnico={t} />
          ))}
        </ul>
      )}
    </section>
  );
}

export function PainelCoordenacao() {
  const { data, isPending, error } = usePainel();
  return (
    <Pagina titulo="Coordenação de esportes" apoio="Como estão as seletivas de todas as modalidades da UFRPE.">
      {isPending && <Carregando />}
      {error && <Aviso>{error.message}</Aviso>}
      {data && (
        <>
          {data.tecnicos_pendentes > 0 && (
            <div className="mb-6">
              <Aviso tipo="info">
                {data.tecnicos_pendentes === 1
                  ? "1 técnico aguarda sua aprovação."
                  : `${data.tecnicos_pendentes} técnicos aguardam sua aprovação.`}{" "}
                <a href="#tecnicos" className="font-semibold underline">Ver a lista</a>
              </Aviso>
            </div>
          )}
          <Placar painel={data} />
          <div className="mt-12 grid gap-12 lg:grid-cols-[1fr_22rem]">
            <section aria-labelledby="esportes">
              <h2 id="esportes" className="text-3xl font-bold text-quadra-escura">Por esporte</h2>
              <p className="mt-1 text-grafite">Inscrições confirmadas em seletivas não canceladas.</p>
              <PorEsporte painel={data} />
            </section>
            <section aria-labelledby="resumo">
              <h2 id="resumo" className="text-3xl font-bold text-quadra-escura">Resumo</h2>
              <Resumo painel={data} />
            </section>
          </div>
        </>
      )}
      <Tecnicos />
    </Pagina>
  );
}
