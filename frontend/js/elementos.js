// Ajudantes para montar pedaços da página com segurança.
//
// Tudo usa textContent (nunca innerHTML): um texto vindo da API, como o nome
// de um produto, aparece exatamente como foi digitado e nunca vira HTML.

/** Cria um elemento com texto. Ex.: texto("span", "Cabo", "detalhe"). */
export function texto(tag, conteudo, classe = "") {
  const elemento = document.createElement(tag);
  elemento.textContent = conteudo;
  if (classe) elemento.className = classe;
  return elemento;
}

/**
 * Célula de tabela com o valor e um rótulo para o celular.
 *
 * No celular, a tabela vira cartões sem cabeçalho: o rótulo ("Preço: ")
 * aparece antes do valor. Em tela larga, o CSS o esconde (o cabeçalho já diz).
 */
export function celula(rotulo, conteudo) {
  const td = document.createElement("td");
  td.append(texto("span", `${rotulo}: `, "rotulo-celular"), conteudo);
  return td;
}
