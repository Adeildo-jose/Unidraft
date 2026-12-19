import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useLocation, useParams } from "react-router";
import { api, baixarArquivo, dados, type InscricaoDoTecnico, type Resultado, type Seletiva } from "../../api/cliente";
import { chaves, useInscricoesDaSeletiva, useRanking, useSeletiva } from "../../api/consultas";
import { Aviso, Carregando, Vazio } from "../../componentes/Avisos";
import { Botao, BotaoLink } from "../../componentes/Botao";
import { classeEntrada } from "../../componentes/Campo";
import { EtiquetaSituacao } from "../../componentes/EtiquetaSituacao";
import { MedidorVagas } from "../../componentes/MedidorVagas";
import { dataCurta, dataPorExtenso } from "../../util/datas";
import { RESULTADO, plural } from "../../util/rotulos";

function perfilResumido(inscricao: InscricaoDoTecnico): string {
  const a = inscricao.atleta;
  const partes = [
    a.curso && (a.periodo ? `${a.curso}, ${a.periodo}º período` : a.curso),
    a.posicao,
    a.altura_cm && `${(a.altura_cm / 100).toLocaleString("pt-BR", { minimumFractionDigits: 2 })} m`,
  ].filter(Boolean);
  return partes.length ? partes.join(". ") : "Perfil ainda não preenchido";
}

// ------------------------------------------------------------------ inscritos

function ListaInscritos({ inscricoes }: { inscricoes: InscricaoDoTecnico[] }) {
  const confirmadas = inscricoes.filter((i) => i.status === "confirmada");
  const espera = inscricoes.filter((i) => i.status === "lista_espera");
  if (inscricoes.length === 0)
    return (
      <Vazio titulo="Ninguém se inscreveu ainda">
        A seletiva já está na vitrine. Compartilhe o link com a sua equipe e nos grupos do curso.
      </Vazio>
    );
  return (
    <div className="space-y-10">
      <section>
        <h3 className="text-2xl font-bold">Confirmados ({confirmadas.length})</h3>
        <ul className="mt-2 border-t border-risco">
          {confirmadas.map((i) => (
            <LinhaAtleta key={i.id} inscricao={i} />
          ))}
        </ul>
      </section>
      {espera.length > 0 && (
        <section>
          <h3 className="text-2xl font-bold">Lista de espera ({espera.length})</h3>
          <p className="mt-1 text-grafite">Na ordem de chegada. Se alguém desistir, o primeiro é confirmado sozinho.</p>
          <ul className="mt-2 border-t border-risco">
            {espera.map((i) => (
              <LinhaAtleta key={i.id} inscricao={i} />
            ))}
          </ul>
        </section>
      )}
    </div>
  );
}

function LinhaAtleta({ inscricao }: { inscricao: InscricaoDoTecnico }) {
  const [aberto, setAberto] = useState(false);
  const a = inscricao.atleta;
  return (
    <li className="border-b border-risco py-4">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex gap-4">
          {inscricao.posicao_espera && (
            <span className="numeros w-6 text-2xl font-bold text-cone-escuro">{inscricao.posicao_espera}</span>
          )}
          <div>
            <p className="font-semibold">{a.nome}</p>
            <p className="text-sm text-grafite">{perfilResumido(inscricao)}</p>
          </div>
        </div>
        <div className="flex items-center gap-3 text-sm text-grafite">
          {inscricao.inscrita_em && <span>Inscrição em {dataCurta(inscricao.inscrita_em)}</span>}
          {a.experiencia && (
            <Botao variante="discreto" tamanho="pequeno" aria-expanded={aberto} onClick={() => setAberto((v) => !v)}>
              {aberto ? "Esconder experiência" : "Ver experiência"}
            </Botao>
          )}
        </div>
      </div>
      {aberto && <p className="mt-3 max-w-prose whitespace-pre-line border-l-4 border-quadra-clara pl-3">{a.experiencia}</p>}
      <p className="mt-1 text-sm">
        <a href={`mailto:${a.email}`} className="text-quadra underline-offset-4 hover:underline">
          {a.email}
        </a>
      </p>
    </li>
  );
}

// ------------------------------------------------------------------ avaliação

const OPCOES_RESULTADO: Resultado[] = ["aprovado", "suplente", "reprovado", "ausente"];

function FichaAvaliacao({ seletiva, inscricao }: { seletiva: Seletiva; inscricao: InscricaoDoTecnico }) {
  const cliente = useQueryClient();
  const [resultado, setResultado] = useState<Resultado | null>(inscricao.resultado ?? null);
  const [notas, setNotas] = useState<Record<string, string>>(() =>
    Object.fromEntries(seletiva.criterios.map((c) => [c, inscricao.notas[c]?.toLocaleString("pt-BR") ?? ""])),
  );
  const [observacao, setObservacao] = useState(inscricao.observacao);
  const ausente = resultado === "ausente";

  const salvar = useMutation({
    mutationFn: () =>
      dados(
        api.PUT("/seletivas/{id_seletiva}/inscricoes/{id_inscricao}/avaliacao", {
          params: { path: { id_seletiva: seletiva.id, id_inscricao: inscricao.id } },
          body: {
            resultado: resultado!,
            notas: ausente ? {} : Object.fromEntries(Object.entries(notas).map(([c, n]) => [c, Number(n.replace(",", "."))])),
            observacao: observacao.trim(),
          },
        }),
      ),
    onSuccess: () => {
      cliente.invalidateQueries({ queryKey: chaves.inscricoes(seletiva.id) });
      cliente.invalidateQueries({ queryKey: chaves.ranking(seletiva.id) });
    },
  });

  const notasOk = Object.values(notas).every((n) => {
    const valor = Number(n.replace(",", "."));
    return n.trim() !== "" && valor >= 0 && valor <= 10;
  });
  const pronto = resultado !== null && (ausente || notasOk);
  const media = notasOk && !ausente
    ? Object.values(notas).reduce((soma, n) => soma + Number(n.replace(",", ".")), 0) / seletiva.criterios.length
    : null;
  const salvoIgual = salvar.isSuccess && !salvar.isPending;

  function alterou<T>(set: (v: T) => void) {
    return (valor: T) => {
      salvar.reset();
      set(valor);
    };
  }

  return (
    <li className="border-b border-risco py-6">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="text-lg font-semibold">{inscricao.atleta.nome}</p>
          <p className="text-sm text-grafite">{perfilResumido(inscricao)}</p>
        </div>
        {inscricao.resultado && !salvar.isPending && (
          <span className="text-sm font-medium text-quadra">Avaliação registrada</span>
        )}
      </div>

      <fieldset className="mt-4">
        <legend className="sr-only">Resultado de {inscricao.atleta.nome}</legend>
        <div className="flex flex-wrap gap-2">
          {OPCOES_RESULTADO.map((opcao) => (
            <label
              key={opcao}
              className="cursor-pointer rounded-full border border-risco bg-white px-3.5 py-1.5 text-sm font-semibold has-checked:border-quadra has-checked:bg-quadra has-checked:text-white has-focus-visible:outline-3 has-focus-visible:outline-cone"
            >
              <input
                type="radio"
                name={`resultado-${inscricao.id}`}
                className="sr-only"
                checked={resultado === opcao}
                onChange={() => alterou(setResultado)(opcao)}
              />
              {RESULTADO[opcao]}
            </label>
          ))}
        </div>
      </fieldset>

      {!ausente && (
        <div className="mt-4 grid grid-cols-2 items-end gap-3 sm:grid-cols-4 lg:grid-cols-5">
          {seletiva.criterios.map((criterio) => (
            <label key={criterio} className="block">
              <span className="mb-1 block text-sm text-grafite">{criterio}</span>
              <input
                inputMode="decimal"
                value={notas[criterio] ?? ""}
                onChange={(e) => alterou(setNotas)({ ...notas, [criterio]: e.target.value })}
                placeholder="0 a 10"
                className={`${classeEntrada} numeros text-xl font-bold placeholder:font-sans placeholder:text-base placeholder:font-normal`}
              />
            </label>
          ))}
          <div className="flex flex-col justify-end">
            <span className="mb-1 block text-sm text-grafite">Média</span>
            <span className="numeros h-[2.875rem] text-3xl font-extrabold leading-[2.875rem] text-quadra" aria-live="polite">
              {media != null ? media.toLocaleString("pt-BR", { maximumFractionDigits: 2 }) : "–"}
            </span>
          </div>
        </div>
      )}

      <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
        <label className="block flex-1">
          <span className="mb-1 block text-sm text-grafite">Observação para o atleta (opcional)</span>
          <input
            value={observacao}
            maxLength={500}
            onChange={(e) => alterou(setObservacao)(e.target.value)}
            className={classeEntrada}
          />
        </label>
        <Botao variante="quadra" carregando={salvar.isPending} disabled={!pronto || salvoIgual} onClick={() => salvar.mutate()}>
          {salvoIgual ? "Salvo" : inscricao.resultado ? "Atualizar avaliação" : "Salvar avaliação"}
        </Botao>
      </div>
      {salvar.error && (
        <div className="mt-3">
          <Aviso>{salvar.error.message}</Aviso>
        </div>
      )}
    </li>
  );
}

function Ranking({ seletiva }: { seletiva: Seletiva }) {
  const { data } = useRanking(seletiva.id, true);
  const avaliados = (data ?? []).filter((p) => p.resultado && p.resultado !== "ausente");
  return (
    <section aria-labelledby="ranking" className="rounded-xl bg-quadra-escura p-6 text-white">
      <h3 id="ranking" className="text-2xl font-bold">Ranking</h3>
      {avaliados.length === 0 ? (
        <p className="mt-2 text-white/75">Aparece aqui conforme você salva as avaliações.</p>
      ) : (
        <ol className="mt-3 divide-y divide-white/15">
          {avaliados.map((p, indice) => (
            <li key={p.id_inscricao} className="flex items-baseline gap-3 py-2.5">
              <span className="numeros w-6 text-xl font-bold text-white/60">{indice + 1}</span>
              <span className="min-w-0 flex-1 truncate">{p.nome}</span>
              <span className="numeros text-2xl font-extrabold">{p.media?.toLocaleString("pt-BR") ?? "–"}</span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

function Avaliacao({ seletiva, inscricoes }: { seletiva: Seletiva; inscricoes: InscricaoDoTecnico[] }) {
  const cliente = useQueryClient();
  const [confirmando, setConfirmando] = useState(false);
  const confirmadas = inscricoes.filter((i) => i.status === "confirmada");
  const avaliadas = confirmadas.filter((i) => i.resultado).length;
  const faltam = confirmadas.length - avaliadas;

  const publicar = useMutation({
    mutationFn: () =>
      dados(api.POST("/seletivas/{id_seletiva}/resultado", { params: { path: { id_seletiva: seletiva.id } } })),
    onSuccess: () => cliente.invalidateQueries({ queryKey: chaves.seletivas }),
  });

  if (confirmadas.length === 0)
    return <Vazio titulo="Ninguém confirmado nesta seletiva">Não há atletas para avaliar.</Vazio>;

  return (
    <div className="grid gap-10 lg:grid-cols-[1fr_20rem]">
      <section aria-labelledby="fichas">
        <h2 id="fichas" className="text-3xl font-bold text-quadra-escura">Avaliação</h2>
        <p className="mt-1 text-grafite">
          Marque o resultado e dê uma nota de 0 a 10 em cada critério. Dá para corrigir até publicar.
        </p>
        <ul className="mt-2 border-t border-risco">
          {confirmadas.map((i) => (
            <FichaAvaliacao key={i.id} seletiva={seletiva} inscricao={i} />
          ))}
        </ul>
      </section>
      <div className="space-y-6 lg:sticky lg:top-6 lg:h-fit">
        <div className="rounded-xl bg-white p-6">
          <p className="numeros text-5xl font-extrabold text-quadra-escura">
            {avaliadas}
            <span className="text-2xl text-grafite">/{confirmadas.length}</span>
          </p>
          <p className="text-grafite">atletas avaliados</p>
          <div className="mt-5 space-y-3">
            {publicar.error && <Aviso>{publicar.error.message}</Aviso>}
            {!confirmando ? (
              <Botao className="w-full" disabled={faltam > 0} onClick={() => setConfirmando(true)}>
                Publicar resultado
              </Botao>
            ) : (
              <>
                <p className="text-sm">
                  Cada atleta recebe o resultado e as notas por e-mail. Depois de publicar, as avaliações não podem mais
                  ser alteradas.
                </p>
                <Botao className="w-full" carregando={publicar.isPending} onClick={() => publicar.mutate()}>
                  Confirmar publicação
                </Botao>
                <Botao variante="discreto" className="w-full" onClick={() => setConfirmando(false)}>
                  Revisar mais um pouco
                </Botao>
              </>
            )}
            {faltam > 0 && (
              <p className="text-sm text-grafite">
                Falta avaliar {plural(faltam, "atleta")} para publicar.
              </p>
            )}
          </div>
        </div>
        <Ranking seletiva={seletiva} />
      </div>
    </div>
  );
}

// ---------------------------------------------------------------- finalizada

function ResultadoFinal({ seletiva, inscricoes }: { seletiva: Seletiva; inscricoes: InscricaoDoTecnico[] }) {
  const ordenadas = inscricoes
    .filter((i) => i.status === "confirmada")
    .sort((a, b) => (b.media ?? -1) - (a.media ?? -1));
  return (
    <section>
      <h2 className="text-3xl font-bold text-quadra-escura">Resultado publicado</h2>
      <p className="mt-1 text-grafite">Os atletas já receberam as notas por e-mail.</p>
      <div className="mt-4 overflow-x-auto rounded-xl bg-white">
        <table className="w-full min-w-[36rem] text-left">
          <thead className="border-b border-risco text-sm text-grafite">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">Atleta</th>
              <th scope="col" className="px-4 py-3 font-medium">Resultado</th>
              {seletiva.criterios.map((c) => (
                <th key={c} scope="col" className="px-4 py-3 text-right font-medium">{c}</th>
              ))}
              <th scope="col" className="px-4 py-3 text-right font-medium">Média</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-risco">
            {ordenadas.map((i) => (
              <tr key={i.id}>
                <th scope="row" className="px-4 py-3 font-semibold">{i.atleta.nome}</th>
                <td className="px-4 py-3">{i.resultado ? RESULTADO[i.resultado] : "–"}</td>
                {seletiva.criterios.map((c) => (
                  <td key={c} className="numeros px-4 py-3 text-right text-lg">{i.notas[c]?.toLocaleString("pt-BR") ?? "–"}</td>
                ))}
                <td className="numeros px-4 py-3 text-right text-xl font-bold text-quadra">{i.media?.toLocaleString("pt-BR") ?? "–"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------- página

function Acoes({ seletiva }: { seletiva: Seletiva }) {
  const cliente = useQueryClient();
  const [confirmando, setConfirmando] = useState(false);
  const futura = ["aberta", "lotada", "inscricoes_encerradas"].includes(seletiva.situacao);
  const baixar = useMutation({
    mutationFn: () => baixarArquivo(`/seletivas/${seletiva.id}/inscricoes.csv`, `seletiva-${seletiva.id}.csv`),
  });
  const cancelar = useMutation({
    mutationFn: () =>
      dados(api.POST("/seletivas/{id_seletiva}/cancelamento", { params: { path: { id_seletiva: seletiva.id } } })),
    onSuccess: () => cliente.invalidateQueries({ queryKey: chaves.seletivas }),
  });

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-3">
        {futura && (
          <BotaoLink to={`/seletivas/${seletiva.id}/editar`} variante="contorno">
            Editar
          </BotaoLink>
        )}
        <Botao variante="contorno" carregando={baixar.isPending} onClick={() => baixar.mutate()}>
          Baixar planilha
        </Botao>
        <BotaoLink to={`/seletivas/${seletiva.id}`} variante="discreto">
          Ver como o atleta vê
        </BotaoLink>
        {futura && !confirmando && (
          <Botao variante="perigo" onClick={() => setConfirmando(true)}>
            Cancelar seletiva
          </Botao>
        )}
      </div>
      {baixar.error && <Aviso>{baixar.error.message}</Aviso>}
      {confirmando && (
        <div className="space-y-3 rounded-lg border border-alerta/30 bg-white p-4">
          <p>
            Todos os inscritos recebem um e-mail avisando do cancelamento. Não é possível desfazer.
          </p>
          {cancelar.error && <Aviso>{cancelar.error.message}</Aviso>}
          <div className="flex flex-wrap gap-3">
            <Botao variante="perigo" carregando={cancelar.isPending} onClick={() => cancelar.mutate()}>
              Confirmar cancelamento
            </Botao>
            <Botao variante="discreto" onClick={() => setConfirmando(false)}>
              Manter seletiva
            </Botao>
          </div>
        </div>
      )}
    </div>
  );
}

export function GerenciarSeletiva() {
  const id = Number(useParams().id);
  const aviso = (useLocation().state as { aviso?: string } | null)?.aviso;
  const seletiva = useSeletiva(id);
  const inscricoes = useInscricoesDaSeletiva(id);

  if (seletiva.isPending) return <div className="mx-auto max-w-6xl px-5"><Carregando /></div>;
  if (seletiva.error) return <div className="mx-auto max-w-6xl px-5 pt-10"><Aviso>{seletiva.error.message}</Aviso></div>;
  const s = seletiva.data;

  return (
    <div className="mx-auto max-w-6xl px-5 pt-10 sm:pt-14">
      {aviso && (
        <div className="mb-6">
          <Aviso tipo="sucesso">{aviso}</Aviso>
        </div>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <EtiquetaSituacao situacao={s.situacao} />
        <span className="text-grafite">{s.esporte}, {s.modalidade.toLowerCase()}</span>
      </div>
      <h1 className="mt-3 max-w-3xl text-4xl font-extrabold text-quadra-escura sm:text-5xl">{s.titulo}</h1>
      <p className="mt-2 text-lg text-grafite first-letter:uppercase">
        {dataPorExtenso(s.data_hora)}. {s.local}
      </p>
      <div className="mt-6 grid gap-6 border-b border-risco pb-8 lg:grid-cols-[1fr_18rem] lg:items-start">
        <Acoes seletiva={s} />
        <MedidorVagas confirmados={s.confirmados} limite={s.limite} emEspera={s.em_espera} />
      </div>

      <div className="mt-10">
        {inscricoes.isPending && <Carregando texto="Carregando as inscrições…" />}
        {inscricoes.error && <Aviso>{inscricoes.error.message}</Aviso>}
        {inscricoes.data &&
          (s.situacao === "em_avaliacao" ? (
            <Avaliacao seletiva={s} inscricoes={inscricoes.data} />
          ) : s.situacao === "finalizada" ? (
            <ResultadoFinal seletiva={s} inscricoes={inscricoes.data} />
          ) : (
            <ListaInscritos inscricoes={inscricoes.data} />
          ))}
      </div>
    </div>
  );
}
