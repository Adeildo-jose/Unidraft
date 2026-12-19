import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { RegrasSenha } from "./CampoSenha";
import { MedidorVagas } from "./MedidorVagas";

describe("MedidorVagas", () => {
  it("anuncia as vagas restantes para leitores de tela", () => {
    render(<MedidorVagas confirmados={5} limite={12} emEspera={0} />);
    const medidor = screen.getByRole("meter", { name: "Vagas preenchidas" });
    expect(medidor).toHaveAttribute("aria-valuenow", "5");
    expect(medidor).toHaveAttribute("aria-valuetext", "7 vagas restantes de 12");
    expect(screen.getByText("7 vagas restantes de 12")).toBeInTheDocument();
  });

  it("usa o singular para uma vaga", () => {
    render(<MedidorVagas confirmados={11} limite={12} emEspera={0} />);
    expect(screen.getByText("1 vaga restante de 12")).toBeInTheDocument();
  });

  it("mostra a fila de espera quando lota", () => {
    render(<MedidorVagas confirmados={4} limite={4} emEspera={3} />);
    expect(screen.getByText("Vagas esgotadas, 3 pessoas na espera")).toBeInTheDocument();
  });
});

describe("RegrasSenha", () => {
  it("marca o que já foi cumprido enquanto a pessoa digita", () => {
    render(<RegrasSenha senha="senha1" />);
    const regras = screen.getAllByRole("listitem").map((item) => item.textContent);
    expect(regras).toEqual([
      "8 a 64 caracteres(pendente)",
      "uma letra maiúscula(pendente)",
      "uma letra minúscula(cumprida)",
      "um número(cumprida)",
      "um caractere especial, como ! @ # ou $(pendente)",
    ]);
  });
});
