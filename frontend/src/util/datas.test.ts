import { describe, expect, it } from "vitest";
import { dataCurta, doCampoLocal, paraCampoLocal, partesDaData, prazoRestante } from "./datas";

describe("datas no horário de Recife", () => {
  it("converte um instante UTC para o campo datetime-local de Recife (UTC-3)", () => {
    expect(paraCampoLocal("2027-03-15T17:00:00Z")).toBe("2027-03-15T14:00");
    expect(paraCampoLocal("2027-03-16T01:30:00Z")).toBe("2027-03-15T22:30");
  });

  it("usa 00h, e não 24h, à meia-noite", () => {
    expect(paraCampoLocal("2027-03-15T03:00:00Z")).toBe("2027-03-15T00:00");
  });

  it("completa os segundos que o campo do navegador não envia", () => {
    expect(doCampoLocal("2027-03-15T14:00")).toBe("2027-03-15T14:00:00");
    expect(doCampoLocal("2027-03-15T14:00:30")).toBe("2027-03-15T14:00:30");
  });

  it("quebra a data nas partes da placa", () => {
    expect(partesDaData("2027-03-15T17:00:00Z")).toEqual({ dia: "15", mes: "mar", semana: "seg", hora: "14:00" });
    expect(dataCurta("2027-03-15T17:00:00Z")).toBe("15/03/2027 às 14:00");
  });
});

describe("prazoRestante", () => {
  const agora = new Date("2027-03-10T12:00:00Z");

  it("não mostra prazo vencido", () => {
    expect(prazoRestante("2027-03-10T11:59:00Z", agora)).toBeNull();
  });

  it("avisa quando o prazo termina hoje, com a hora local", () => {
    expect(prazoRestante("2027-03-10T21:00:00Z", agora)).toBe("Inscrições até hoje às 18:00");
  });

  it("conta os dias que faltam", () => {
    expect(prazoRestante("2027-03-11T15:00:00Z", agora)).toBe("Inscrições até amanhã");
    expect(prazoRestante("2027-03-15T12:00:00Z", agora)).toBe("Inscrições por mais 5 dias");
  });
});
