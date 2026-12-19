import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router";
import { api, dados, type AlteracaoSeletiva, type ModalidadeSeletiva, type NovaSeletiva, type Seletiva } from "../../api/cliente";
import { chaves, useSeletiva } from "../../api/consultas";
import { Aviso, Carregando } from "../../componentes/Avisos";
import { Botao, BotaoLink } from "../../componentes/Botao";
import { Campo, classeEntrada } from "../../componentes/Campo";
import { EditorCriterios } from "../../componentes/EditorCriterios";
import { Pagina } from "../../componentes/Moldura";
import { useSessao } from "../../sessao/Sessao";
import { doCampoLocal, paraCampoLocal } from "../../util/datas";

type Form = {
  titulo: string;
  local: string;
  data_hora: string;
  prazo_inscricao: string;
  limite: string;
  modalidade: ModalidadeSeletiva;
  descricao: string;
  requisitos: string;
  criterios: string[];
};

const VAZIO: Form = {
  titulo: "",
  local: "",
  data_hora: "",
  prazo_inscricao: "",
  limite: "20",
  modalidade: "Misto",
  descricao: "",
  requisitos: "",
  criterios: ["Técnica", "Tática", "Condicionamento físico"],
};

function daSeletiva(s: Seletiva): Form {
  return {
    titulo: s.titulo,
    local: s.local,
    data_hora: paraCampoLocal(s.data_hora),
    prazo_inscricao: paraCampoLocal(s.prazo_inscricao),
    limite: String(s.limite),
    modalidade: s.modalidade,
    descricao: s.descricao,
    requisitos: s.requisitos,
    criterios: s.criterios,
  };
}

function validar(form: Form, agora = new Date()): Partial<Record<keyof Form, string>> {
  const erros: Partial<Record<keyof Form, string>> = {};
  if (form.titulo.trim().length < 3) erros.titulo = "Dê um título com pelo menos 3 letras.";
  if (form.local.trim().length < 3) erros.local = "Informe onde a seletiva acontece.";
  if (!form.data_hora) erros.data_hora = "Escolha a data e o horário.";
  else if (new Date(form.data_hora) <= agora) erros.data_hora = "A data precisa estar no futuro.";
  if (form.prazo_inscricao && form.data_hora && form.prazo_inscricao > form.data_hora)
    erros.prazo_inscricao = "O prazo não pode passar do horário da seletiva.";
  const limite = Number(form.limite);
  if (!Number.isInteger(limite) || limite < 1 || limite > 500) erros.limite = "Use um número de 1 a 500.";
  if (form.criterios.length === 0) erros.criterios = "Adicione pelo menos um critério.";
  return erros;
}

function FormularioSeletiva({ inicial, seletiva }: { inicial: Form; seletiva?: Seletiva }) {
  const cliente = useQueryClient();
  const navegar = useNavigate();
  const [form, setForm] = useState(inicial);
  const [tentou, setTentou] = useState(false);
  const erros = validar(form);
  const editando = seletiva !== undefined;

  const salvar = useMutation({
    mutationFn: async () => {
      if (!seletiva) {
        const corpo: NovaSeletiva = {
          titulo: form.titulo.trim(),
          local: form.local.trim(),
          data_hora: doCampoLocal(form.data_hora),
          prazo_inscricao: form.prazo_inscricao ? doCampoLocal(form.prazo_inscricao) : null,
          limite: Number(form.limite),
          modalidade: form.modalidade,
          descricao: form.descricao.trim(),
          requisitos: form.requisitos.trim(),
          criterios: form.criterios,
        };
        return dados(api.POST("/seletivas", { body: corpo }));
      }
      // Na edição, só vai o que mudou.
      const corpo: AlteracaoSeletiva = {};
      if (form.titulo !== inicial.titulo) corpo.titulo = form.titulo.trim();
      if (form.local !== inicial.local) corpo.local = form.local.trim();
      if (form.data_hora !== inicial.data_hora) corpo.data_hora = doCampoLocal(form.data_hora);
      if (form.prazo_inscricao !== inicial.prazo_inscricao && form.prazo_inscricao)
        corpo.prazo_inscricao = doCampoLocal(form.prazo_inscricao);
      if (form.limite !== inicial.limite) corpo.limite = Number(form.limite);
      if (form.modalidade !== inicial.modalidade) corpo.modalidade = form.modalidade;
      if (form.descricao !== inicial.descricao) corpo.descricao = form.descricao.trim();
      if (form.requisitos !== inicial.requisitos) corpo.requisitos = form.requisitos.trim();
      if (form.criterios.join("\n") !== inicial.criterios.join("\n")) corpo.criterios = form.criterios;
      return dados(
        api.PATCH("/seletivas/{id_seletiva}", { params: { path: { id_seletiva: seletiva.id } }, body: corpo }),
      );
    },
    onSuccess: (salva) => {
      cliente.invalidateQueries({ queryKey: chaves.seletivas });
      navegar(`/seletivas/${salva.id}/gerenciar`, { state: { aviso: editando ? "Alterações salvas." : "Seletiva publicada." } });
    },
  });

  function alterar<C extends keyof Form>(campo: C, valor: Form[C]) {
    setForm((atual) => ({ ...atual, [campo]: valor }));
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    setTentou(true);
    if (Object.keys(erros).length === 0) salvar.mutate();
  }

  const erro = (campo: keyof Form) => (tentou ? erros[campo] : undefined);
  const datasMudaram = editando && (form.data_hora !== inicial.data_hora || form.local !== inicial.local);

  return (
    <form onSubmit={enviar} noValidate className="grid max-w-3xl gap-6 sm:grid-cols-2">
      <Campo rotulo="Título" erro={erro("titulo")} className="sm:col-span-2">
        <input
          value={form.titulo}
          maxLength={120}
          onChange={(e) => alterar("titulo", e.target.value)}
          placeholder="Ex.: Seletiva de futsal feminino 2027.1"
          className={classeEntrada}
        />
      </Campo>
      <Campo rotulo="Local" erro={erro("local")} className="sm:col-span-2">
        <input
          value={form.local}
          maxLength={200}
          onChange={(e) => alterar("local", e.target.value)}
          placeholder="Ex.: Ginásio do DEFIS, campus Dois Irmãos"
          className={classeEntrada}
        />
      </Campo>
      <Campo rotulo="Data e horário" dica="Horário de Recife." erro={erro("data_hora")}>
        <input type="datetime-local" value={form.data_hora} onChange={(e) => alterar("data_hora", e.target.value)} className={classeEntrada} />
      </Campo>
      <Campo rotulo="Inscrições até" opcional dica="Sem prazo, as inscrições vão até o horário da seletiva." erro={erro("prazo_inscricao")}>
        <input
          type="datetime-local"
          value={form.prazo_inscricao}
          max={form.data_hora || undefined}
          onChange={(e) => alterar("prazo_inscricao", e.target.value)}
          className={classeEntrada}
        />
      </Campo>
      <Campo rotulo="Vagas" dica="Quem chegar depois entra na lista de espera." erro={erro("limite")}>
        <input
          type="number"
          min={1}
          max={500}
          inputMode="numeric"
          value={form.limite}
          onChange={(e) => alterar("limite", e.target.value)}
          className={classeEntrada}
        />
      </Campo>
      <Campo rotulo="Modalidade">
        <select value={form.modalidade} onChange={(e) => alterar("modalidade", e.target.value as ModalidadeSeletiva)} className={classeEntrada}>
          <option>Misto</option>
          <option>Feminino</option>
          <option>Masculino</option>
        </select>
      </Campo>
      <Campo rotulo="Sobre a seletiva" opcional className="sm:col-span-2" dica="Para quem é, como vai funcionar, o que a equipe procura.">
        <textarea rows={4} maxLength={2000} value={form.descricao} onChange={(e) => alterar("descricao", e.target.value)} className={classeEntrada} />
      </Campo>
      <Campo rotulo="O que levar e requisitos" opcional className="sm:col-span-2">
        <textarea
          rows={3}
          maxLength={1000}
          value={form.requisitos}
          onChange={(e) => alterar("requisitos", e.target.value)}
          placeholder="Ex.: tênis de quadra, garrafa de água e atestado médico."
          className={classeEntrada}
        />
      </Campo>
      <Campo
        rotulo="Critérios de avaliação"
        dica="Cada atleta recebe uma nota de 0 a 10 em cada critério. A média define o ranking."
        erro={erro("criterios")}
        className="sm:col-span-2"
      >
        <EditorCriterios valor={form.criterios} onChange={(lista) => alterar("criterios", lista)} />
      </Campo>

      <div className="space-y-4 sm:col-span-2">
        {datasMudaram && (
          <Aviso tipo="info">Os inscritos recebem um e-mail avisando da mudança de data ou local.</Aviso>
        )}
        {salvar.error && <Aviso>{salvar.error.message}</Aviso>}
        {tentou && Object.keys(erros).length > 0 && <Aviso>Confira os campos marcados.</Aviso>}
        <div className="flex flex-wrap gap-3">
          <Botao type="submit" carregando={salvar.isPending}>
            {editando ? "Salvar alterações" : "Publicar seletiva"}
          </Botao>
          <BotaoLink to={editando ? `/seletivas/${seletiva.id}/gerenciar` : "/painel"} variante="discreto">
            Cancelar
          </BotaoLink>
        </div>
      </div>
    </form>
  );
}

export function NovaSeletiva() {
  const { usuario } = useSessao();
  return (
    <Pagina titulo="Nova seletiva" apoio={usuario?.esporte ? `Seletiva de ${usuario.esporte}.` : undefined}>
      {usuario?.status !== "ativa" ? (
        <Aviso tipo="info">Sua conta precisa ser aprovada pela coordenação antes de publicar seletivas.</Aviso>
      ) : !usuario.esporte ? (
        <Aviso tipo="info">Escolha o esporte da sua equipe no perfil antes de criar a seletiva.</Aviso>
      ) : (
        <FormularioSeletiva inicial={VAZIO} />
      )}
    </Pagina>
  );
}

export function EditarSeletiva() {
  const id = Number(useParams().id);
  const { data, isPending, error } = useSeletiva(id);
  return (
    <Pagina titulo="Editar seletiva" apoio={data?.titulo}>
      {isPending && <Carregando />}
      {error && <Aviso>{error.message}</Aviso>}
      {data && <FormularioSeletiva key={data.id} inicial={daSeletiva(data)} seletiva={data} />}
    </Pagina>
  );
}
