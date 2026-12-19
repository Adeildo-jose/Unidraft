import { BotaoLink } from "../componentes/Botao";

export function NaoEncontrado() {
  return (
    <div className="mx-auto max-w-6xl px-5 pt-16">
      <p className="numeros text-8xl font-extrabold text-quadra/25">404</p>
      <h1 className="mt-2 text-4xl font-extrabold text-quadra-escura">Essa página saiu da quadra</h1>
      <p className="mt-3 max-w-prose text-lg text-grafite">
        O endereço pode estar errado, ou a seletiva foi removida.
      </p>
      <BotaoLink to="/seletivas" className="mt-6">
        Ver seletivas abertas
      </BotaoLink>
    </div>
  );
}
