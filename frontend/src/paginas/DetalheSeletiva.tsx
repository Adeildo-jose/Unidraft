import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useParams } from "react-router";
import { api, dados, type Seletiva } from "../api/cliente";
import { chaves, useMinhasInscricoes, useMinhasSeletivas, useSeletiva } from "../api/consultas";
import { Aviso, Carregando } from "../componentes/Avisos";
import { Botao, BotaoLink } from "../componentes/Botao";
import { EtiquetaSituacao } from "../componentes/EtiquetaSituacao";
import { MedidorVagas } from "../componentes/MedidorVagas";
import { ResultadoAtleta } from "../componentes/ResultadoAtleta";
import { useSessao } from "../sessao/Sessao";
import { dataPorExtenso, prazoRestante } from "../util/datas";
import { NaoEncontrado } from "./NaoEncontrado";

function PainelAtleta({ seletiva }: { seletiva: Seletiva }) {
  const cliente = useQueryClient();
  const minhas = useMinhasInscricoes();
  const minha = minhas.data?.find((s) => s.id === seletiva.id)?.minha_inscricao ?? null;
  const caminho = { params: { path: { id_seletiva: seletiva.id } } };
  const aoConcluir = () => cliente.invalidateQueries({ queryKey: chaves.seletivas });

  const inscrever = useMutation({
    mutationFn: () => dados(api.POST("/seletivas/{id_seletiva}/inscricao", caminho)),
    onSuccess: aoConcluir,
  });
  const cancelar = useMutation({
    mutationFn: () => dados(api.DELETE("/seletivas/{id_seletiva}/inscricao", caminho)),
    onSuccess: aoConcluir,
  });
  const erro = inscrever.error ?? cancelar.error;
  const aceitando = seletiva.situacao === "aberta" || seletiva.situacao === "lotada";
  const futura = aceitando || seletiva.situacao === "inscricoes_encerradas";

  if (minhas.isPending) return <Carregando texto="Conferindo sua inscrição…" />;

  return (
    <div className="space-y-4">
      {erro && <Aviso>{erro.message}</Aviso>}
      {minha?.status === "confirmada" && seletiva.situacao !== "finalizada" && (
        <Aviso tipo="sucesso">Você está inscrito. Chega um lembrete por e-mail na véspera.</Aviso>
      )}
      {minha?.status === "lista_espera" && (
        <Aviso tipo="info">
          Você está na lista de espera, na posição {minha.posicao_espera}. Se uma vaga abrir, sua inscrição é
          confirmada sozinha e você recebe um e-mail.
        </Aviso>
      )}
      {minha && seletiva.situacao === "finalizada" && <ResultadoAtleta inscricao={minha} />}
      {minha && futura && (
        <Botao variante="perigo" carregando={cancelar.isPending} onClick={() => cancelar.mutate()}>
          {minha.status === "lista_espera" ? "Sair da lista de espera" : "Cancelar minha inscrição"}
        </Botao>
      )}
      {!minha && aceitando && (
        <Botao carregando={inscrever.isPending} onClick={() => inscrever.mutate()} className="w-full">
          {seletiva.situacao === "lotada" ? "Entrar na lista de espera" : "Quero me inscrever"}
        </Botao>
      )}
      {!minha && !aceitando && (
        <p className="text-grafite">As inscrições desta seletiva não estão mais abertas.</p>
      )}
    </div>
  );
}

function PainelTecnico({ seletiva }: { seletiva: Seletiva }) {
  const { data } = useMinhasSeletivas();
  const dono = data?.some((s) => s.id === seletiva.id);
  if (!dono) return <p className="text-grafite">Seletivas são para atletas. Esta pertence a outro técnico.</p>;
  return (
    <BotaoLink to={`/seletivas/${seletiva.id}/gerenciar`} variante="quadra" className="w-full">
      Gerenciar esta seletiva
    </BotaoLink>
  );
}

function Inscricao({ seletiva }: { seletiva: Seletiva }) {
  const { usuario } = useSessao();
  if (!usuario) {
    const volta = encodeURIComponent(`/seletivas/${seletiva.id}`);
    return (
      <div className="space-y-3">
        <p className="text-grafite">Entre com seu e-mail @ufrpe.br para se inscrever.</p>
        <BotaoLink to={`/entrar?volta=${volta}`} className="w-full">
          Entrar e me inscrever
        </BotaoLink>
        <BotaoLink to={`/cadastro?volta=${volta}`} variante="contorno" className="w-full">
          Criar conta
        </BotaoLink>
      </div>
    );
  }
  if (usuario.funcao === "Atleta") return <PainelAtleta seletiva={seletiva} />;
  if (usuario.funcao === "Técnico") return <PainelTecnico seletiva={seletiva} />;
  return <p className="text-grafite">Inscrições são feitas pelos atletas.</p>;
}

export function DetalheSeletiva() {
  const id = Number(useParams().id);
  const { data: seletiva, isPending, error } = useSeletiva(id);

  if (isPending) return <div className="mx-auto max-w-6xl px-5"><Carregando /></div>;
  if (error?.status === 404 || !seletiva) return <NaoEncontrado />;

  const prazo = prazoRestante(seletiva.prazo_inscricao);
  return (
    <article className="mx-auto max-w-6xl px-5 pt-10 sm:pt-14">
      <div className="flex flex-wrap items-center gap-3">
        <EtiquetaSituacao situacao={seletiva.situacao} />
        <span className="text-grafite">
          {seletiva.esporte}, {seletiva.modalidade.toLowerCase()}
        </span>
      </div>
      <h1 className="mt-3 max-w-3xl text-4xl font-extrabold text-quadra-escura sm:text-6xl">{seletiva.titulo}</h1>

      <div className="mt-10 grid gap-10 lg:grid-cols-[1fr_22rem]">
        <div className="space-y-8">
          <dl className="grid gap-5 sm:grid-cols-2">
            <div>
              <dt className="text-sm text-grafite">Quando</dt>
              <dd className="mt-0.5 text-lg font-semibold first-letter:uppercase">{dataPorExtenso(seletiva.data_hora)}</dd>
            </div>
            <div>
              <dt className="text-sm text-grafite">Onde</dt>
              <dd className="mt-0.5 text-lg font-semibold">{seletiva.local}</dd>
            </div>
            <div>
              <dt className="text-sm text-grafite">Inscrições até</dt>
              <dd className="mt-0.5 text-lg font-semibold first-letter:uppercase">{dataPorExtenso(seletiva.prazo_inscricao)}</dd>
            </div>
            <div>
              <dt className="text-sm text-grafite">Técnico responsável</dt>
              <dd className="mt-0.5 text-lg font-semibold">{seletiva.tecnico || "A definir"}</dd>
            </div>
          </dl>

          {seletiva.descricao && (
            <section>
              <h2 className="text-2xl font-bold">Sobre a seletiva</h2>
              <p className="mt-2 max-w-prose whitespace-pre-line text-lg">{seletiva.descricao}</p>
            </section>
          )}
          {seletiva.requisitos && (
            <section>
              <h2 className="text-2xl font-bold">O que levar e requisitos</h2>
              <p className="mt-2 max-w-prose whitespace-pre-line text-lg">{seletiva.requisitos}</p>
            </section>
          )}
          <section>
            <h2 className="text-2xl font-bold">Como você será avaliado</h2>
            <p className="mt-2 text-grafite">O técnico dá uma nota de 0 a 10 em cada critério:</p>
            <ul className="mt-3 flex flex-wrap gap-2">
              {seletiva.criterios.map((criterio) => (
                <li key={criterio} className="rounded-full border border-quadra/30 bg-white px-3 py-1 font-medium text-quadra-escura">
                  {criterio}
                </li>
              ))}
            </ul>
          </section>
        </div>

        <aside aria-label="Inscrição" className="h-fit rounded-xl bg-white p-6 lg:sticky lg:top-6">
          {["aberta", "lotada", "inscricoes_encerradas"].includes(seletiva.situacao) && (
            <div className="mb-6">
              <MedidorVagas confirmados={seletiva.confirmados} limite={seletiva.limite} emEspera={seletiva.em_espera} />
              {prazo && <p className="mt-1 text-sm font-medium text-tinta">{prazo}</p>}
            </div>
          )}
          <div>
            <Inscricao seletiva={seletiva} />
          </div>
        </aside>
      </div>
    </article>
  );
}
