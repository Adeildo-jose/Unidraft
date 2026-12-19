import { describe, expect, it } from "vitest";
import { emailValido, REGRAS_SENHA, senhaValida } from "./senha";

describe("regras de senha (as mesmas da API)", () => {
  it.each(["Senha@123", "Ação#2027", "ÚltimoTeste9!"])("aceita %s", (senha) => {
    expect(senhaValida(senha)).toBe(true);
  });

  it.each([
    ["curta", "Ab@1"],
    ["sem maiúscula", "senha@123"],
    ["sem minúscula", "SENHA@123"],
    ["sem número", "Senha@abc"],
    ["sem especial", "Senha1234"],
    ["só espaço como especial", "Senha 1234"],
    ["longa demais", `Aa1!${"x".repeat(61)}`],
  ])("recusa senha %s", (_motivo, senha) => {
    expect(senhaValida(senha)).toBe(false);
  });

  it("diz qual regra falta", () => {
    const faltando = REGRAS_SENHA.filter((regra) => !regra.ok("senhafraca")).map((regra) => regra.texto);
    expect(faltando).toEqual(["uma letra maiúscula", "um número", "um caractere especial, como ! @ # ou $"]);
  });
});

describe("e-mail institucional", () => {
  it("aceita endereços da UFRPE, ignorando caixa e espaços", () => {
    expect(emailValido("maria.silva@ufrpe.br")).toBe(true);
    expect(emailValido("  Joao_Souza@UFRPE.br ")).toBe(true);
  });

  it("recusa outros domínios e formatos quebrados", () => {
    expect(emailValido("maria@gmail.com")).toBe(false);
    expect(emailValido("maria@ufrpe.br.com")).toBe(false);
    expect(emailValido("maria..silva@ufrpe.br")).toBe(false);
    expect(emailValido(".maria@ufrpe.br")).toBe(false);
  });
});
