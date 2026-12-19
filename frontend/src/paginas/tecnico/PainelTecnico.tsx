import type { Seletiva } from "../../api/cliente";
import { useMinhasSeletivas } from "../../api/consultas";
import { Aviso, Carregando, Vazio } from "../../componentes/Avisos";
import { BotaoLink } from "../../componentes/Botao";
import { LinhaSeletiva } from "../../componentes/LinhaSeletiva";
import { Pagina } from "../../componentes/Moldura";
import { useSessao } from "../../sessao/Sessao";
import { plural } from "../../util/rotulos";

function Grupo({ titulo, apoio, seletivas }: { titulo: string; apoio?: string; seletivas: Seletiva[] }) {
  if (seletivas.length === 0) return null;
  return (
    <section className="mt-12 first:mt-0">
      <h2 className="text-3xl font-bold text-quadra-escura">{titulo}</h2>
      {apoio && <p className="mt-1 text-grafite">{apoio}</p>}
      <ul className="mt-2 border-t border-risco">
        {seletivas.map((s) => (
          <LinhaSeletiva key={s.id} seletiva={s} para={`/seletivas/${s.id}/gerenciar`} />
        ))}
      </ul>
    </section>
  );
}

export function PainelTecnico() {
  const { usuario } = useSessao();
  const { data, isPending, error } = useMinhasSeletivas();
  const aprovado = usuario?.status === "ativa";
  const todas = data ?? [];
  const avaliar = todas.filter((s) => s.situacao === "em_avaliacao");
  const proximas = todas
    .filter((s) => ["aberta", "lotada", "inscricoes_encerradas"].includes(s.situacao))
    .sort((a, b) => a.data_hora.localeCompare(b.data_hora));
  const encerradas = todas.filter((s) => s.situacao === "finalizada" || s.situacao === "cancelada");

  return (
    <Pagina
      titulo="Suas seletivas"
      apoio={usuario?.esporte ? `${usuario.esporte}, equipe ${usuario.modalidade.toLowerCase()}.` : undefined}
      acoes={aprovado && usuario?.esporte && <BotaoLink to="/seletivas/nova">Nova seletiva</BotaoLink>}
    >
      {usuario?.status === "pendente" && (
        <div className="mb-8">
          <Aviso tipo="info">
            Sua conta aguarda a aprovação da coordenação de esportes. Você recebe um e-mail assim que puder publicar
            seletivas.
          </Aviso>
        </div>
      )}
      {usuario?.status === "recusada" && (
        <div className="mb-8">
          <Aviso>A coordenação não aprovou sua conta de técnico. Procure a coordenação de esportes para revisar.</Aviso>
        </div>
      )}
      {aprovado && !usuario?.esporte && (
        <div className="mb-8">
          <Aviso tipo="info">Escolha o esporte da sua equipe no perfil antes de criar a primeira seletiva.</Aviso>
        </div>
      )}

      {isPending && <Carregando />}
      {error && <Aviso>{error.message}</Aviso>}
      {data && todas.length === 0 && aprovado && (
        <Vazio
          titulo="Nenhuma seletiva publicada ainda"
          acao={usuario?.esporte && <BotaoLink to="/seletivas/nova">Publicar a primeira seletiva</BotaoLink>}
        >
          Defina data, local, vagas e os critérios de avaliação. A seletiva aparece na vitrine pública na hora.
        </Vazio>
      )}

      <Grupo
        titulo="Para avaliar"
        apoio={`${plural(avaliar.length, "seletiva já aconteceu", "seletivas já aconteceram")}. Registre as notas e publique o resultado.`}
        seletivas={avaliar}
      />
      <Grupo titulo="Próximas" seletivas={proximas} />
      <Grupo titulo="Encerradas" seletivas={encerradas} />
    </Pagina>
  );
}
