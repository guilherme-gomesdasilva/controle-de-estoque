// Tela de estoque: o que precisa ser reposto e o estoque de todos os produtos.

import { chamarApi } from "./api.js";
import { celula, texto } from "./elementos.js";
import { iniciarPaginaProtegida, mostrarMensagem } from "./pagina.js";

const filtros = document.querySelector("#filtros");
const seletorCategoria = document.querySelector("#filtro-categoria");
const avisoDaPagina = document.querySelector("#aviso-da-pagina");
// A lista filtrada tem aviso próprio: um erro dela some quando a próxima busca der certo.
const avisoDaLista = document.querySelector("#aviso-da-lista");

// Número do último pedido da lista: respostas de pedidos antigos são ignoradas.
let ultimoPedidoDaLista = 0;

if (await iniciarPaginaProtegida()) {
  filtros.addEventListener("submit", (evento) => {
    evento.preventDefault();
    carregarEstoque();
  });
  await Promise.all([carregarAlertas(), carregarCategorias(), carregarEstoque()]);
}

// --- Repor estoque (alertas) ----------------------------------------------

async function carregarAlertas() {
  try {
    const alertas = await chamarApi("/api/estoque/alertas");
    document.querySelector("#alertas").replaceChildren(...alertas.map(linhaDoAlerta));
    document.querySelector("#caixa-alertas").hidden = alertas.length === 0;
    document.querySelector("#sem-alertas").hidden = alertas.length > 0;
    // O título diz quantos são, para quem bate o olho (ou ouve o leitor de tela).
    document.querySelector("#titulo-alertas").textContent =
      alertas.length ? `Repor estoque (${alertas.length})` : "Repor estoque";
  } catch (erro) {
    mostrarMensagem(avisoDaPagina, erro.message);
  }
}

function linhaDoAlerta(item) {
  const linha = document.createElement("tr");
  linha.append(
    cabecalhoDoProduto(item),
    celula("Estoque", situacaoDoEstoque(item)),
    celula("Mínimo", String(item.estoque_minimo)),
    celula("Comprar", `${item.falta_para_o_minimo} unidade(s)`),
    celulaDeAcao(linkParaMovimentar(item, "entrada", "Registrar entrada")),
  );
  return linha;
}

// --- Todos os produtos ---------------------------------------------------

async function carregarCategorias() {
  try {
    const categorias = await chamarApi("/api/produtos/categorias");
    seletorCategoria.append(...categorias.map((nome) => new Option(nome, nome)));
  } catch (erro) {
    mostrarMensagem(avisoDaPagina, erro.message);
  }
}

async function carregarEstoque() {
  const dados = new FormData(filtros);
  const parametros = new URLSearchParams();
  if (dados.get("busca").trim()) parametros.set("busca", dados.get("busca").trim());
  if (dados.get("categoria")) parametros.set("categoria", dados.get("categoria"));

  const estePedido = ++ultimoPedidoDaLista;
  try {
    const itens = await chamarApi(`/api/estoque?${parametros}`);
    if (estePedido !== ultimoPedidoDaLista) return; // chegou atrasada: já há uma mais nova
    mostrarMensagem(avisoDaLista, "");
    document.querySelector("#todos").replaceChildren(...itens.map(linhaDoProduto));
    document.querySelector("#lista-vazia").hidden = itens.length > 0;
    document.querySelector("#caixa-todos").hidden = itens.length === 0;
  } catch (erro) {
    if (estePedido === ultimoPedidoDaLista) mostrarMensagem(avisoDaLista, erro.message);
  }
}

function linhaDoProduto(item) {
  const linha = document.createElement("tr");
  linha.append(
    cabecalhoDoProduto(item),
    celula("Categoria", item.categoria),
    celula("Estoque", situacaoDoEstoque(item)),
    celula("Mínimo", String(item.estoque_minimo)),
    celula("Situação", etiquetaDaSituacao(item)),
    celulaDeAcao(linkParaMovimentar(item, null, "Movimentar"), linkParaHistorico(item)),
  );
  return linha;
}

// --- Pedaços usados nas duas tabelas -------------------------------------

/** Nome do produto (cabeçalho da linha), com o código interno embaixo. */
function cabecalhoDoProduto(item) {
  const th = document.createElement("th");
  th.scope = "row";
  th.append(item.nome, texto("span", item.codigo_interno, "detalhe"));
  return th;
}

/** O número do estoque, em vermelho quando está abaixo do mínimo. */
function situacaoDoEstoque(item) {
  return texto("span", String(item.estoque_atual), item.abaixo_do_minimo ? "valor-negativo" : "");
}

/** "Zerado", "Abaixo do mínimo" ou "Ok": em texto, não só em cor. */
function etiquetaDaSituacao(item) {
  if (item.estoque_atual === 0) return texto("span", "Zerado", "etiqueta etiqueta-erro");
  if (item.abaixo_do_minimo) return texto("span", "Abaixo do mínimo", "etiqueta etiqueta-alerta");
  return texto("span", "Ok", "etiqueta etiqueta-ok");
}

/** Link para a tela de movimentações com o produto (e o tipo) já escolhidos. */
function linkParaMovimentar(item, tipo, rotulo) {
  const parametros = new URLSearchParams({ produto_id: item.id });
  if (tipo) parametros.set("tipo", tipo);
  return linkDeAcao(`/movimentacoes.html?${parametros}`, rotulo, item.nome);
}

function linkParaHistorico(item) {
  return linkDeAcao(`/historico.html?produto_id=${item.id}`, "Histórico", item.nome);
}

/**
 * Link com cara de botão. O texto visível é curto ("Movimentar"); o leitor
 * de tela ouve também o nome do produto ("Movimentar Cabo USB-C"), senão
 * todos os links da tabela soariam iguais.
 */
function linkDeAcao(endereco, rotulo, nomeDoProduto) {
  const link = document.createElement("a");
  link.href = endereco;
  link.className = "botao botao-secundario botao-pequeno";
  link.append(rotulo, texto("span", ` ${nomeDoProduto}`, "visualmente-escondido"));
  return link;
}

function celulaDeAcao(...links) {
  // Os links ficam numa <div> dentro da célula: pôr "display: flex" direto
  // no <td> faria ele deixar de se comportar como célula de tabela.
  const acoes = document.createElement("div");
  acoes.className = "acoes";
  acoes.append(...links);
  const td = document.createElement("td");
  td.append(acoes);
  return td;
}
