import { describe, expect, it } from "vitest";
import { destinoSeguro } from "./navegacao";

describe("destinoSeguro", () => {
  it("mantém caminhos do próprio site", () => {
    expect(destinoSeguro("/seletivas/4")).toBe("/seletivas/4");
    expect(destinoSeguro("/seletivas?esporte=Futsal")).toBe("/seletivas?esporte=Futsal");
  });

  it.each([null, "", "https://golpe.com", "//golpe.com", "/\\golpe.com", "javascript:alert(1)"])(
    "troca %j pelo painel",
    (volta) => {
      expect(destinoSeguro(volta)).toBe("/painel");
    },
  );
});
