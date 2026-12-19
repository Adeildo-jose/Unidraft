import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { api, dados, type AlteracaoPerfil, type Modalidade, type Usuario } from "../api/cliente";
import { chaves } from "../api/consultas";
import { Aviso } from "../componentes/Avisos";
import { Botao, BotaoLink } from "../componentes/Botao";
import { Campo, classeEntrada } from "../componentes/Campo";
import { EntradaSenha, RegrasSenha } from "../componentes/CampoSenha";
import { Pagina } from "../componentes/Moldura";
import { SeletorEsporte } from "../componentes/SeletorEsporte";
import { useSessao } from "../sessao/Sessao";
import { STATUS_CONTA } from "../util/rotulos";
import { senhaValida } from "../util/senha";

function Secao({ titulo, apoio, children }: { titulo: string; apoio?: string; children: React.ReactNode }) {
  return (
    <section className="grid gap-6 border-t border-risco py-10 lg:grid-cols-[18rem_1fr]">
      <div>
        <h2 className="text-2xl font-bold text-quadra-escura">{titulo}</h2>
        {apoio && <p className="mt-1 text-grafite">{apoio}</p>}
      </div>
      <div className="max-w-2xl">{children}</div>
    </section>
  );
}

type Formulario = {
  nome: string;
  modalidade: Modalidade;
  esporte: string;
  curso: string;
  periodo: string;
  posicao: string;
  altura_cm: string;
  experiencia: string;
};

function doUsuario(usuario: Usuario): Formulario {
  return {
    nome: usuario.nome,
    modalidade: usuario.modalidade,
    esporte: usuario.esporte ?? "",
    curso: usuario.curso,
    periodo: usuario.periodo?.toString() ?? "",
    posicao: usuario.posicao,
    altura_cm: usuario.altura_cm?.toString() ?? "",
    experiencia: usuario.experiencia,
  };
}

/** Só envia o que mudou (a API trata campos ausentes como "manter"). */
function alteracoes(antes: Formulario, depois: Formulario): AlteracaoPerfil {
  const mudou = (campo: keyof Formulario) => antes[campo] !== depois[campo];
  const numero = (valor: string) => (valor.trim() ? Number(valor) : null);
  const saida: AlteracaoPerfil = {};
  if (mudou("nome")) saida.nome = depois.nome.trim();
  if (mudou("modalidade")) saida.modalidade = depois.modalidade;
  if (mudou("esporte")) saida.esporte = depois.esporte;
  if (mudou("curso")) saida.curso = depois.curso.trim();
  if (mudou("posicao")) saida.posicao = depois.posicao.trim();
  if (mudou("experiencia")) saida.experiencia = depois.experiencia.trim();
  if (mudou("periodo")) saida.periodo = numero(depois.periodo);
  if (mudou("altura_cm")) saida.altura_cm = numero(depois.altura_cm);
  return saida;
}

function DadosDoPerfil({ usuario }: { usuario: Usuario }) {
  const cliente = useQueryClient();
  const [form, setForm] = useState(() => doUsuario(usuario));
  const atleta = usuario.funcao === "Atleta";
  const tecnico = usuario.funcao === "Técnico";

  const salvar = useMutation({
    mutationFn: (corpo: AlteracaoPerfil) => dados(api.PATCH("/me", { body: corpo })),
    onSuccess: (atualizado) => {
      cliente.setQueryData(chaves.eu, atualizado);
      cliente.invalidateQueries({ queryKey: chaves.seletivas });
      setForm(doUsuario(atualizado));
    },
  });
  const corpo = alteracoes(doUsuario(usuario), form);
  const temMudanca = Object.keys(corpo).length > 0;

  function alterar<C extends keyof Formulario>(campo: C, valor: Formulario[C]) {
    salvar.reset();
    setForm((atual) => ({ ...atual, [campo]: valor }));
  }

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    salvar.mutate(corpo);
  }

  return (
    <form onSubmit={enviar} className="grid gap-5 sm:grid-cols-2">
      <Campo rotulo="Nome completo" className="sm:col-span-2">
        <input value={form.nome} onChange={(e) => alterar("nome", e.target.value)} className={classeEntrada} />
      </Campo>
      <Campo rotulo="E-mail" dica="O e-mail institucional não pode ser trocado." className="sm:col-span-2">
        <input value={usuario.email} disabled className={classeEntrada} />
      </Campo>
      {(atleta || tecnico) && (
        <>
          <Campo rotulo="Esporte" dica={tecnico ? "As seletivas que você criar serão deste esporte." : undefined}>
            <SeletorEsporte value={form.esporte} onChange={(e) => alterar("esporte", e.target.value)} />
          </Campo>
          <Campo rotulo="Modalidade">
            <select
              value={form.modalidade}
              onChange={(e) => alterar("modalidade", e.target.value as Modalidade)}
              className={classeEntrada}
            >
              <option>Feminino</option>
              <option>Masculino</option>
            </select>
          </Campo>
        </>
      )}
      {atleta && (
        <>
          <Campo rotulo="Curso" opcional className="sm:col-span-2">
            <input
              value={form.curso}
              onChange={(e) => alterar("curso", e.target.value)}
              placeholder="Ex.: Licenciatura em Educação Física"
              className={classeEntrada}
            />
          </Campo>
          <Campo rotulo="Período" opcional>
            <input
              type="number"
              min={1}
              max={14}
              inputMode="numeric"
              value={form.periodo}
              onChange={(e) => alterar("periodo", e.target.value)}
              className={classeEntrada}
            />
          </Campo>
          <Campo rotulo="Altura em centímetros" opcional>
            <input
              type="number"
              min={100}
              max={250}
              inputMode="numeric"
              value={form.altura_cm}
              onChange={(e) => alterar("altura_cm", e.target.value)}
              placeholder="Ex.: 175"
              className={classeEntrada}
            />
          </Campo>
          <Campo rotulo="Posição" opcional className="sm:col-span-2">
            <input
              value={form.posicao}
              onChange={(e) => alterar("posicao", e.target.value)}
              placeholder="Ex.: ala, levantadora, goleiro"
              className={classeEntrada}
            />
          </Campo>
          <Campo
            rotulo="Experiência"
            opcional
            dica="Times em que jogou, competições, há quanto tempo pratica."
            className="sm:col-span-2"
          >
            <textarea
              rows={4}
              value={form.experiencia}
              onChange={(e) => alterar("experiencia", e.target.value)}
              className={classeEntrada}
            />
          </Campo>
        </>
      )}
      <div className="flex flex-wrap items-center gap-4 sm:col-span-2">
        <Botao type="submit" carregando={salvar.isPending} disabled={!temMudanca}>
          Salvar perfil
        </Botao>
        {salvar.isSuccess && !temMudanca && (
          <span role="status" className="font-medium text-quadra">
            Perfil salvo.
          </span>
        )}
      </div>
      {salvar.error && (
        <div className="sm:col-span-2">
          <Aviso>{salvar.error.message}</Aviso>
        </div>
      )}
    </form>
  );
}

function AlterarSenha() {
  const { sair } = useSessao();
  const navegar = useNavigate();
  const [atual, setAtual] = useState("");
  const [nova, setNova] = useState("");
  const alterar = useMutation({
    mutationFn: () => dados(api.PUT("/me/senha", { body: { senha_atual: atual, nova_senha: nova } })),
    onSuccess: () => {
      // Trocar a senha encerra todas as sessões, inclusive esta.
      sair();
      navegar("/entrar", { replace: true });
    },
  });

  return (
    <form
      onSubmit={(evento) => {
        evento.preventDefault();
        alterar.mutate();
      }}
      className="space-y-5"
    >
      {alterar.error && <Aviso>{alterar.error.message}</Aviso>}
      <Campo rotulo="Senha atual">
        <EntradaSenha autoComplete="current-password" value={atual} onChange={(e) => setAtual(e.target.value)} />
      </Campo>
      <Campo rotulo="Senha nova">
        <EntradaSenha autoComplete="new-password" value={nova} onChange={(e) => setNova(e.target.value)} />
      </Campo>
      <RegrasSenha senha={nova} />
      <Botao type="submit" variante="contorno" carregando={alterar.isPending} disabled={!atual || !senhaValida(nova)}>
        Alterar senha
      </Botao>
    </form>
  );
}

function ExcluirConta({ usuario }: { usuario: Usuario }) {
  const { sair } = useSessao();
  const navegar = useNavigate();
  const [confirmando, setConfirmando] = useState(false);
  const [senha, setSenha] = useState("");
  const excluir = useMutation({
    mutationFn: () => dados(api.POST("/me/exclusao", { body: { senha } })),
    onSuccess: () => {
      sair();
      navegar("/", { replace: true });
    },
  });
  const efeito =
    usuario.funcao === "Técnico"
      ? "Suas seletivas futuras serão canceladas e os inscritos, avisados por e-mail."
      : "Você sai das seletivas futuras, e quem está na lista de espera fica com a sua vaga.";

  if (!confirmando)
    return (
      <Botao variante="perigo" onClick={() => setConfirmando(true)}>
        Excluir minha conta
      </Botao>
    );

  return (
    <form
      onSubmit={(evento) => {
        evento.preventDefault();
        excluir.mutate();
      }}
      className="space-y-4 rounded-lg border border-alerta/30 bg-white p-5"
    >
      <p className="font-semibold">A exclusão é definitiva.</p>
      <p className="text-grafite">{efeito}</p>
      {excluir.error && <Aviso>{excluir.error.message}</Aviso>}
      <Campo rotulo="Digite sua senha para confirmar">
        <EntradaSenha autoComplete="current-password" value={senha} onChange={(e) => setSenha(e.target.value)} />
      </Campo>
      <div className="flex flex-wrap gap-3">
        <Botao type="submit" variante="perigo" carregando={excluir.isPending} disabled={!senha}>
          Excluir conta definitivamente
        </Botao>
        <Botao variante="discreto" onClick={() => setConfirmando(false)}>
          Manter minha conta
        </Botao>
      </div>
    </form>
  );
}

export function Perfil() {
  const { usuario } = useSessao();
  const [parametros] = useSearchParams();
  if (!usuario) return null;
  const novo = parametros.has("bem-vindo");
  const pendente = usuario.funcao === "Técnico" && usuario.status !== "ativa";

  return (
    <Pagina
      titulo={usuario.funcao === "Coordenação" ? "Sua conta" : "Seu perfil"}
      apoio={`${usuario.funcao}${pendente ? `, ${STATUS_CONTA[usuario.status].toLowerCase()}` : ""}.`}
      acoes={
        novo && (
          <BotaoLink to={usuario.funcao === "Atleta" ? "/seletivas" : "/painel"} variante="contorno">
            {usuario.funcao === "Atleta" ? "Ver seletivas" : "Ir para o painel"}
          </BotaoLink>
        )
      }
    >
      {novo && (
        <div className="mb-8">
          <Aviso tipo="sucesso">
            Conta criada. {usuario.funcao === "Atleta"
              ? "Escolha seu esporte e complete o perfil: é o que o técnico vê na sua inscrição."
              : "Escolha o esporte da sua equipe. A coordenação vai liberar sua conta para publicar seletivas."}
          </Aviso>
        </div>
      )}
      <Secao
        titulo="Dados"
        apoio={usuario.funcao === "Atleta" ? "O técnico vê estas informações quando você se inscreve." : undefined}
      >
        <DadosDoPerfil key={usuario.id} usuario={usuario} />
      </Secao>
      <Secao titulo="Senha" apoio="Ao trocar a senha, você precisa entrar de novo em todos os aparelhos.">
        <AlterarSenha />
      </Secao>
      {usuario.funcao !== "Coordenação" && (
        <Secao titulo="Excluir conta">
          <ExcluirConta usuario={usuario} />
        </Secao>
      )}
    </Pagina>
  );
}
