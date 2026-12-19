import { describe, expect, it } from "vitest";
import { dados, ErroApi, mensagemDoErro } from "./cliente";

describe("mensagemDoErro", () => {
  it("usa a mensagem da API quando ela vem pronta", () => {
    expect(mensagemDoErro({ detail: "Vagas esgotadas." }, 409)).toBe("Vagas esgotadas.");
  });

  it("aponta os campos de um erro de validação, sem repetir", () => {
    const corpo = {
      detail: [
        { loc: ["body", "vagas"], msg: "x" },
        { loc: ["body", "vagas"], msg: "y" },
        { loc: ["body", "local"], msg: "z" },
      ],
    };
    expect(mensagemDoErro(corpo, 422)).toBe("Confira o campo vagas, local.");
  });

  it("cai numa mensagem por status quando o corpo não ajuda", () => {
    expect(mensagemDoErro(undefined, 404)).toBe("Não encontramos o que você procurava.");
    expect(mensagemDoErro("<html>", 502)).toMatch(/Algo deu errado/);
  });
});

describe("dados", () => {
  const resposta = (status: number) => new Response(null, { status });

  it("devolve os dados de uma resposta bem-sucedida", async () => {
    await expect(dados(Promise.resolve({ data: { ok: true }, response: resposta(200) }))).resolves.toEqual({ ok: true });
  });

  it("transforma a recusa da API em ErroApi", async () => {
    const chamada = dados(Promise.resolve({ error: { detail: "Seletiva cancelada." }, response: resposta(409) }));
    await expect(chamada).rejects.toEqual(new ErroApi(409, "Seletiva cancelada."));
    await expect(chamada).rejects.toHaveProperty("status", 409);
  });

  it("trata falha de rede como status 0", async () => {
    await expect(dados(Promise.reject(new TypeError("Failed to fetch")))).rejects.toHaveProperty("status", 0);
  });
});
