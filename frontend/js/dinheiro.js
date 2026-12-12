// Conversão entre o que a pessoa digita ("12,50") e o que a API guarda (1250 centavos).
//
// Sem float em nenhum momento: o texto é separado em "reais" e "centavos" e
// cada parte vira um número inteiro. (Com float, 0.1 + 0.2 dá 0.30000000000000004.)

// Aceita: 12   12,5   12,50   1234,56   1.234,56   R$ 1.234,56
// O ponto só vale como separador de milhar (grupos de 3 números).
const FORMATO_REAIS = /^(\d{1,3}(?:\.\d{3})+|\d+)(?:,(\d{1,2}))?$/;

/**
 * "12,50" -> 1250. Devolve null se o texto não for um valor válido.
 * Ex.: reaisParaCentavos("1.234,5") === 123450
 */
export function reaisParaCentavos(texto) {
  const limpo = texto.trim().replace(/^R\$/, "").trim(); // "trim" tira espaços das pontas
  const partes = FORMATO_REAIS.exec(limpo);
  if (!partes) {
    return null;
  }
  const reais = partes[1].replaceAll(".", "");
  if (reais.length > 12) {
    return null; // número gigante: nem chega perto de um preço de verdade
  }
  const centavos = (partes[2] ?? "").padEnd(2, "0"); // "5" vira "50"
  return Number(reais) * 100 + Number(centavos);
}

/** 1250 -> "12,50" (para colocar de volta num campo do formulário). */
export function centavosParaTexto(centavos) {
  const texto = String(centavos).padStart(3, "0"); // 5 -> "005"
  return `${texto.slice(0, -2)},${texto.slice(-2)}`;
}

/** 123450 -> "R$ 1.234,50" (para mostrar em listas e relatórios). */
export function formatarReais(centavos) {
  const reais = Math.trunc(centavos / 100); // divisão de inteiros: sem erro de arredondamento
  const resto = String(centavos % 100).padStart(2, "0");
  return `R$ ${reais.toLocaleString("pt-BR")},${resto}`;
}
