import { useMutation } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";
import { Link, useNavigate, useSearchParams } from "react-router";
import { api, dados, type Modalidade } from "../../api/cliente";
import { Aviso } from "../../componentes/Avisos";
import { Botao, BotaoLink } from "../../componentes/Botao";
import { Campo, classeEntrada } from "../../componentes/Campo";
import { EntradaSenha, RegrasSenha } from "../../componentes/CampoSenha";
import { TelaAcesso } from "../../componentes/TelaAcesso";
import { useSessao } from "../../sessao/Sessao";
import { destinoSeguro } from "../../util/navegacao";
import { emailValido, senhaValida } from "../../util/senha";

type Funcao = "Atleta" | "Técnico";

const FUNCOES: { valor: Funcao; titulo: string; texto: string }[] = [
  { valor: "Atleta", titulo: "Sou atleta", texto: "Quero me inscrever em seletivas." },
  { valor: "Técnico", titulo: "Sou técnico", texto: "Vou organizar seletivas da minha equipe." },
];

export function Cadastro() {
  const { entrar } = useSessao();
  const navegar = useNavigate();
  const [parametros] = useSearchParams();
  const [funcao, setFuncao] = useState<Funcao>("Atleta");
  const [nome, setNome] = useState("");
  const [email, setEmail] = useState("");
  const [senha, setSenha] = useState("");
  const [modalidade, setModalidade] = useState<Modalidade>("Feminino");
  const [tentou, setTentou] = useState(false);

  const cadastro = useMutation({
    mutationFn: async () => {
      const usuario = await dados(
        api.POST("/auth/cadastro", {
          body: { nome: nome.trim(), email: email.trim(), senha, modalidade, funcao },
        }),
      );
      // Sem confirmação de e-mail obrigatória, a pessoa já entra direto.
      if (usuario.email_confirmado) await entrar(usuario.email, senha);
      return usuario;
    },
    onSuccess: (usuario) => {
      if (!usuario.email_confirmado) return;
      const volta = parametros.get("volta");
      navegar(volta ? destinoSeguro(volta) : "/perfil?bem-vindo=1", { replace: true });
    },
  });

  const erros = {
    nome: nome.trim().length < 3 ? "Informe seu nome completo." : null,
    email: !emailValido(email) ? "Use seu e-mail institucional, terminado em @ufrpe.br." : null,
    senha: !senhaValida(senha) ? "A senha ainda não cumpre todas as regras." : null,
  };
  const sufixo = parametros.size ? `?${parametros}` : "";

  function enviar(evento: FormEvent) {
    evento.preventDefault();
    setTentou(true);
    if (Object.values(erros).some(Boolean)) return;
    cadastro.mutate();
  }

  if (cadastro.data && !cadastro.data.email_confirmado) {
    return (
      <TelaAcesso titulo="Confira seu e-mail">
        <p className="text-lg">
          Enviamos um link de confirmação para <strong>{cadastro.data.email}</strong>. Abra o link para ativar sua
          conta. Ele vale por 48 horas.
        </p>
        <p className="mt-3 text-grafite">Não chegou? Confira o spam, ou peça outro link na tela de entrar.</p>
        <BotaoLink to="/entrar" variante="contorno" className="mt-6">
          Ir para a tela de entrar
        </BotaoLink>
      </TelaAcesso>
    );
  }

  return (
    <TelaAcesso
      titulo="Criar conta"
      apoio="Só com e-mail institucional da UFRPE."
      rodape={
        <>
          Já tem conta?{" "}
          <Link to={`/entrar${sufixo}`} className="font-semibold text-quadra underline-offset-4 hover:underline">
            Entrar
          </Link>
        </>
      }
    >
      <form onSubmit={enviar} className="space-y-5" noValidate>
        {cadastro.error && <Aviso>{cadastro.error.message}</Aviso>}

        <fieldset>
          <legend className="mb-2 text-sm font-semibold">Como você vai usar o Unidraft?</legend>
          <div className="grid gap-3 sm:grid-cols-2">
            {FUNCOES.map((opcao) => (
              <label
                key={opcao.valor}
                className="cursor-pointer rounded-lg border-2 border-risco p-4 has-checked:border-quadra has-checked:bg-quadra-clara/40 has-focus-visible:outline-3 has-focus-visible:outline-cone"
              >
                <input
                  type="radio"
                  name="funcao"
                  value={opcao.valor}
                  checked={funcao === opcao.valor}
                  onChange={() => setFuncao(opcao.valor)}
                  className="sr-only"
                />
                <span className="block font-semibold">{opcao.titulo}</span>
                <span className="block text-sm text-grafite">{opcao.texto}</span>
              </label>
            ))}
          </div>
          {funcao === "Técnico" && (
            <p className="mt-2 text-sm text-grafite">
              A coordenação de esportes libera as contas de técnico antes da primeira seletiva.
            </p>
          )}
        </fieldset>

        <Campo rotulo="Nome completo" erro={tentou ? erros.nome : null}>
          <input autoComplete="name" value={nome} onChange={(e) => setNome(e.target.value)} className={classeEntrada} />
        </Campo>
        <Campo rotulo="E-mail institucional" erro={tentou ? erros.email : null}>
          <input
            type="email"
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            placeholder="nome.sobrenome@ufrpe.br"
            className={classeEntrada}
          />
        </Campo>
        <Campo
          rotulo={funcao === "Atleta" ? "Você compete no" : "Sua equipe é do"}
          dica="Define quais seletivas aparecem para você."
        >
          <select
            value={modalidade}
            onChange={(e) => setModalidade(e.target.value as Modalidade)}
            className={classeEntrada}
          >
            <option value="Feminino">Feminino</option>
            <option value="Masculino">Masculino</option>
          </select>
        </Campo>
        <Campo rotulo="Senha" erro={tentou ? erros.senha : null}>
          <EntradaSenha autoComplete="new-password" value={senha} onChange={(e) => setSenha(e.target.value)} />
        </Campo>
        <RegrasSenha senha={senha} />

        <Botao type="submit" carregando={cadastro.isPending} className="w-full">
          Criar conta
        </Botao>
      </form>
    </TelaAcesso>
  );
}
