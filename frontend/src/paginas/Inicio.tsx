import { Link } from "react-router";
import { useSeletivasAbertas } from "../api/consultas";
import { BotaoLink } from "../componentes/Botao";
import { DataPlaca } from "../componentes/DataPlaca";
import { MedidorVagas } from "../componentes/MedidorVagas";
import { Quadra } from "../componentes/Quadra";
import { useSessao } from "../sessao/Sessao";

function ProximasSeletivas() {
  const { data, isPending, isError } = useSeletivasAbertas();
  const proximas = (data ?? []).slice(0, 3);

  return (
    <section aria-labelledby="proximas" className="relative rounded-xl bg-quadra-escura/70 p-5 ring-1 ring-white/15 backdrop-blur-sm sm:p-6">
      <div className="flex items-baseline justify-between gap-4">
        <h2 id="proximas" className="text-2xl font-bold text-white">
          Próximas seletivas
        </h2>
        {proximas.length > 0 && (
          <Link to="/seletivas" className="text-sm font-semibold text-white/85 underline-offset-4 hover:underline">
            Ver todas
          </Link>
        )}
      </div>

      {isPending && <p className="mt-6 text-white/70">Carregando as seletivas…</p>}
      {isError && <p className="mt-6 text-white/80">Não foi possível carregar as seletivas agora.</p>}
      {data && proximas.length === 0 && (
        <p className="mt-6 max-w-sm text-white/85">
          Nenhuma seletiva aberta no momento. Quando um técnico publicar uma, ela aparece aqui.
        </p>
      )}

      <ul className="mt-2">
        {proximas.map((seletiva) => (
          <li key={seletiva.id} className="relative grid grid-cols-[4rem_1fr] gap-x-4 border-b border-white/15 py-4 last:border-0">
            <DataPlaca iso={seletiva.data_hora} clara />
            <div className="min-w-0">
              <h3 className="font-sans text-base font-semibold leading-snug text-white">
                <Link to={`/seletivas/${seletiva.id}`} className="after:absolute after:inset-0 hover:underline">
                  {seletiva.titulo}
                </Link>
              </h3>
              <p className="mb-2.5 truncate text-sm text-white/75">
                {seletiva.esporte}, {seletiva.modalidade.toLowerCase()}. {seletiva.local}
              </p>
              <MedidorVagas confirmados={seletiva.confirmados} limite={seletiva.limite} emEspera={seletiva.em_espera} claro />
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

const PASSOS = [
  {
    titulo: "Monte seu perfil",
    texto: "Esporte, modalidade, curso, posição e experiência. É o que o técnico vê quando abre a lista de inscritos.",
  },
  {
    titulo: "Inscreva-se",
    texto: "Vagas esgotadas? Você entra na lista de espera e é chamado sozinho se alguém desistir.",
  },
  {
    titulo: "Compareça",
    texto: "Na véspera chega um lembrete por e-mail com a data, o local e o que levar.",
  },
  {
    titulo: "Receba o resultado",
    texto: "Aprovado, suplente ou não desta vez, com a sua nota em cada critério.",
  },
];

function ComoFunciona() {
  return (
    <section aria-labelledby="como-funciona" className="mx-auto max-w-6xl px-5 pt-20 sm:pt-28">
      <h2 id="como-funciona" className="max-w-2xl text-4xl font-extrabold text-quadra-escura sm:text-5xl">
        Do aviso no mural ao resultado no seu e-mail
      </h2>
      <p className="mt-3 max-w-xl text-lg text-grafite">O caminho do atleta em uma seletiva, do começo ao fim.</p>

      <ol className="relative mt-12 grid gap-10 sm:grid-cols-2 lg:grid-cols-4 lg:gap-8">
        {/* A linha lateral da quadra, ligando as etapas. */}
        <span aria-hidden="true" className="absolute left-0 right-0 top-[1.6rem] hidden h-0.5 bg-risco lg:block" />
        {PASSOS.map((passo, indice) => (
          <li key={passo.titulo} className="relative">
            <span className="numeros relative inline-flex size-[3.25rem] items-center justify-center rounded-full border-2 border-quadra bg-piso text-3xl font-extrabold text-quadra">
              {indice + 1}
            </span>
            <h3 className="mt-4 font-sans text-xl font-semibold text-tinta">{passo.titulo}</h3>
            <p className="mt-1.5 text-grafite">{passo.texto}</p>
          </li>
        ))}
      </ol>
    </section>
  );
}

const FICHA = [
  { criterio: "Técnica", nota: 8.5 },
  { criterio: "Tática", nota: 7 },
  { criterio: "Condicionamento", nota: 9 },
];

function ParaTecnicos() {
  return (
    <section aria-labelledby="tecnicos" className="mx-auto mt-24 grid max-w-6xl items-center gap-12 px-5 lg:grid-cols-[1fr_26rem]">
      <div>
        <h2 id="tecnicos" className="max-w-xl text-4xl font-extrabold text-quadra-escura sm:text-5xl">
          Para técnicos, a prancheta inteira em um lugar
        </h2>
        <ul className="mt-8 max-w-xl space-y-4 text-lg">
          <li>
            <strong className="font-semibold">Publique a seletiva</strong>
            <span className="text-grafite"> com local, prazo, requisitos e os critérios que você vai avaliar.</span>
          </li>
          <li>
            <strong className="font-semibold">Veja quem vem</strong>
            <span className="text-grafite">, com curso, posição e altura de cada inscrito, e baixe tudo em planilha.</span>
          </li>
          <li>
            <strong className="font-semibold">Avalie na quadra</strong>
            <span className="text-grafite">: presença e nota por critério, com o ranking montado na hora.</span>
          </li>
          <li>
            <strong className="font-semibold">Publique o resultado</strong>
            <span className="text-grafite"> e cada atleta recebe as próprias notas por e-mail.</span>
          </li>
        </ul>
        <p className="mt-8 max-w-xl text-grafite">
          Contas de técnico são liberadas pela coordenação de esportes, que acompanha as seletivas de todas as
          modalidades num painel próprio.
        </p>
      </div>

      {/* Uma ficha de avaliação de exemplo: mostra o produto em vez de descrevê-lo. */}
      <figure className="rounded-xl bg-white p-6 shadow-[0_1px_0_#c9d4ce,0_18px_40px_-24px_rgba(18,58,44,0.45)]">
        <div className="flex items-start justify-between gap-4">
          <div>
            <p className="font-semibold">Bia Souza</p>
            <p className="text-sm text-grafite">Agronomia, 3º período. Ala, 1,72 m</p>
          </div>
          <span className="rounded-full bg-quadra px-2.5 py-0.5 text-xs font-semibold text-white">Aprovada</span>
        </div>
        <dl className="mt-5 divide-y divide-risco border-y border-risco">
          {FICHA.map((item) => (
            <div key={item.criterio} className="flex items-center justify-between py-2.5">
              <dt className="text-grafite">{item.criterio}</dt>
              <dd className="numeros text-2xl font-bold">{item.nota.toLocaleString("pt-BR")}</dd>
            </div>
          ))}
        </dl>
        <div className="mt-4 flex items-baseline justify-between">
          <span className="font-semibold">Média</span>
          <span className="numeros text-4xl font-extrabold text-quadra">8,17</span>
        </div>
        <figcaption className="mt-4 text-sm text-grafite">Ficha de avaliação, como o técnico preenche na seletiva.</figcaption>
      </figure>
    </section>
  );
}

export function Inicio() {
  const { usuario } = useSessao();
  return (
    <>
      <section className="relative overflow-hidden bg-quadra">
        {/* No desktop a quadra começa depois do título e fica atrás da súmula; no celular, discreta ao fundo. */}
        <Quadra className="pointer-events-none absolute -right-40 -top-8 h-[115%] opacity-25 lg:left-[calc(50%+3rem)] lg:right-auto lg:opacity-90" />
        <div className="relative mx-auto grid max-w-6xl gap-12 px-5 pb-16 pt-14 sm:pb-20 sm:pt-20 lg:grid-cols-[1fr_25rem] lg:items-center">
          <div>
            <h1 className="max-w-[11ch] text-placa font-extrabold text-white">
              Sua vaga no time da Rural começa aqui
            </h1>
            <p className="mt-6 max-w-lg text-lg text-white/85 sm:text-xl">
              Veja as seletivas abertas das equipes da UFRPE, inscreva-se em um minuto e receba o resultado por
              e-mail.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <BotaoLink to="/seletivas">Ver seletivas abertas</BotaoLink>
              {usuario ? (
                <BotaoLink to="/painel" variante="linha">
                  Ir para o meu painel
                </BotaoLink>
              ) : (
                <BotaoLink to="/cadastro" variante="linha">
                  Criar conta
                </BotaoLink>
              )}
            </div>
          </div>
          <ProximasSeletivas />
        </div>
      </section>
      <ComoFunciona />
      <ParaTecnicos />
    </>
  );
}
