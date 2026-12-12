// Nomes em português para os valores que a API usa, e formatação de datas.
// Usados pelas telas de movimentações, estoque e histórico.

export const NOMES_DOS_TIPOS = {
  entrada: "Entrada",
  saida: "Saída",
  perda: "Perda",
  ajuste: "Ajuste",
};

export const NOMES_DOS_MOTIVOS = {
  defeito: "Defeito",
  quebra: "Quebra",
  furto: "Furto",
  vencimento: "Vencimento",
  outro: "Outro",
};

// A API manda as datas em UTC; quem usa a loja quer ver no horário de Brasília,
// esteja o computador em que fuso estiver.
const FORMATO_DATA_HORA = new Intl.DateTimeFormat("pt-BR", {
  dateStyle: "short",
  timeStyle: "short",
  timeZone: "America/Sao_Paulo",
});

/** "2026-03-10T15:30:00Z" -> "10/03/2026, 12:30" (horário de Brasília). */
export function formatarDataHora(textoIso) {
  return FORMATO_DATA_HORA.format(new Date(textoIso));
}

/** 5 -> "+5"; -3 -> "−3" (com o sinal de menos de verdade, mais legível). */
export function quantidadeComSinal(quantidade) {
  return quantidade > 0 ? `+${quantidade}` : `−${Math.abs(quantidade)}`;
}
