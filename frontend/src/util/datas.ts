/** Datas sempre no horário de Recife, onde as seletivas acontecem. */
export const FUSO = "America/Recife";

function formato(opcoes: Intl.DateTimeFormatOptions) {
  return new Intl.DateTimeFormat("pt-BR", { timeZone: FUSO, ...opcoes });
}

const diaDoMes = formato({ day: "numeric" });
const mesCurto = formato({ month: "short" });
const semanaCurta = formato({ weekday: "short" });
const hora = formato({ hour: "2-digit", minute: "2-digit" });
const completa = formato({ weekday: "long", day: "numeric", month: "long", year: "numeric" });
const curta = formato({ day: "2-digit", month: "2-digit", year: "numeric" });

export function partesDaData(iso: string) {
  const data = new Date(iso);
  return {
    dia: diaDoMes.format(data),
    mes: mesCurto.format(data).replace(".", ""),
    semana: semanaCurta.format(data).replace(".", ""),
    hora: hora.format(data),
  };
}

/** "sábado, 15 de março de 2027, às 14:00" */
export function dataPorExtenso(iso: string): string {
  const data = new Date(iso);
  return `${completa.format(data)}, às ${hora.format(data)}`;
}

/** "15/03/2027 às 14:00" */
export function dataCurta(iso: string): string {
  const data = new Date(iso);
  return `${curta.format(data)} às ${hora.format(data)}`;
}

/** Valor para um <input type="datetime-local"> no horário de Recife: "2027-03-15T14:00". */
export function paraCampoLocal(iso: string): string {
  const partes = Object.fromEntries(
    formato({
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    })
      .formatToParts(new Date(iso))
      .map((p) => [p.type, p.value]),
  );
  return `${partes.year}-${partes.month}-${partes.day}T${partes.hour}:${partes.minute}`;
}

/** O campo datetime-local vem sem fuso; a API entende como horário de Recife. */
export function doCampoLocal(valor: string): string {
  return valor.length === 16 ? `${valor}:00` : valor;
}

/** "termina hoje às 18:00", "termina amanhã", "termina em 5 dias". */
export function prazoRestante(iso: string, agora: Date = new Date()): string | null {
  const fim = new Date(iso);
  const diferenca = fim.getTime() - agora.getTime();
  if (diferenca <= 0) return null;
  const dias = Math.floor(diferenca / 86_400_000);
  if (dias === 0) return `Inscrições até hoje às ${hora.format(fim)}`;
  if (dias === 1) return "Inscrições até amanhã";
  return `Inscrições por mais ${dias} dias`;
}
