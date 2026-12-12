// Tela de movimentações: registrar entrada, saída, perda ou ajuste.

import { chamarApi } from "./api.js";
import { celula, texto } from "./elementos.js";
import { limparErros, marcarCampo, mostrarErrosNosCampos } from "./formulario.js";
import { iniciarPaginaProtegida, mostrarMensagem } from "./pagina.js";
import { NOMES_DOS_MOTIVOS, NOMES_DOS_TIPOS, formatarDataHora, quantidadeComSinal } from "./textos.js";

const formulario = document.querySelector("#formulario-movimentacao");
const buscaProduto = document.querySelector("#busca-produto");
const seletorProduto = document.querySelector("#produto_id");
const estoqueDoProduto = document.querySelector("#estoque-do-produto");
const botaoRegistrar = document.querySelector("#botao-registrar");
const avisoDoFormulario = document.querySelector("#aviso-do-formulario");
const avisoDeSucesso = document.querySelector("#aviso-de-sucesso");
const avisoDaPagina = document.querySelector("#aviso-da-pagina");
const corpoRecentes = document.querySelector("#recentes");

const EXPLICACOES = {
  entrada: "Mercadoria que chegou: compra, devolução de cliente…",
  saida: "Venda ou retirada do estoque.",
  perda: "Produto perdido: defeito, quebra, furto, vencimento…",
  ajuste: "Correção depois de uma contagem ou de um lançamento errado.",
};

// Limites da API, conferidos já na tela para a mensagem aparecer junto ao campo.
const QUANTIDADE_MAXIMA = 1_000_000;
const ID_MAXIMO = 2_147_483_647;

let produtos = []; // produtos ativos, como vieram da API
let salvando = false;
// Números do último pedido de cada lista: respostas de pedidos antigos são ignoradas.
let ultimoPedidoProdutos = 0;
let ultimoPedidoRecentes = 0;
// Vindo de outra tela com ?produto_id=5, esse produto já começa escolhido
// (só na primeira vez que a lista é montada).
let produtoPedidoNaUrl = new URLSearchParams(location.search).get("produto_id");

if (await iniciarPaginaProtegida()) {
  formulario.addEventListener("change", atualizarCamposVisiveis);
  formulario.addEventListener("submit", registrar);
  formulario.addEventListener("input", apagarErroDoCampo);
  buscaProduto.addEventListener("input", () => preencherProdutos());
  buscaProduto.addEventListener("keydown", escolherComEnter);
  seletorProduto.addEventListener("change", mostrarEstoqueDoProduto);
  atualizarCamposVisiveis();
  await Promise.all([carregarProdutos(), carregarRecentes()]);
}

// --- Produtos ------------------------------------------------------------

async function carregarProdutos() {
  const estePedido = ++ultimoPedidoProdutos;
  try {
    const recebidos = await chamarApi("/api/produtos?ativo=true");
    if (estePedido !== ultimoPedidoProdutos) return; // chegou atrasada: já há uma mais nova
    produtos = recebidos;
    preencherProdutos();
  } catch (erro) {
    if (estePedido === ultimoPedidoProdutos) mostrarMensagem(avisoDaPagina, erro.message);
  }
}

/** Produtos que combinam com a busca (nome, código ou código de barras). */
function produtosDaBusca() {
  const busca = buscaProduto.value.trim().toLowerCase();
  if (!busca) return produtos;
  return produtos.filter((p) =>
    [p.nome, p.codigo_interno, p.ean ?? ""].some((valor) => valor.toLowerCase().includes(busca)),
  );
}

/** Refaz a lista de produtos (respeitando a busca), sem perder o escolhido. */
function preencherProdutos() {
  const escolhido = produtoPedidoNaUrl ?? seletorProduto.value;
  produtoPedidoNaUrl = null;
  const encontrados = produtosDaBusca();
  const vazio = new Option(encontrados.length ? "Escolha o produto…" : "Nenhum produto encontrado", "");
  vazio.disabled = true;
  seletorProduto.replaceChildren(
    vazio,
    ...encontrados.map((p) => new Option(`${p.nome} (${p.codigo_interno}) · estoque: ${p.estoque_atual}`, String(p.id))),
  );
  seletorProduto.value = encontrados.some((p) => String(p.id) === escolhido) ? escolhido : "";
  mostrarEstoqueDoProduto();
}

/**
 * Enter na busca: se só um produto combina, ele é escolhido e o cursor vai
 * para a quantidade. É assim que funciona com leitor de código de barras.
 */
function escolherComEnter(evento) {
  if (evento.key !== "Enter") return;
  evento.preventDefault(); // não envia o formulário
  // Quem digita em japonês, chinês etc. usa o Enter para confirmar as letras:
  // nesse caso o Enter não é para nós.
  if (evento.isComposing || evento.keyCode === 229) return;

  const encontrados = produtosDaBusca();
  if (encontrados.length === 1) {
    seletorProduto.value = String(encontrados[0].id);
    mostrarEstoqueDoProduto();
    formulario.quantidade.focus();
  } else {
    seletorProduto.focus(); // vários (ou nenhum): a pessoa escolhe na lista
  }
}

function produtoEscolhido() {
  return produtos.find((p) => String(p.id) === seletorProduto.value) ?? null;
}

function mostrarEstoqueDoProduto() {
  const produto = produtoEscolhido();
  estoqueDoProduto.textContent = produto ? `Estoque atual: ${produto.estoque_atual} unidade(s).` : "";
}

// --- Campos que dependem do tipo -----------------------------------------

function tipoEscolhido() {
  return formulario.tipo.value; // "entrada", "saida", "perda" ou "ajuste"
}

/** Mostra só os campos que fazem sentido para o tipo escolhido. */
function atualizarCamposVisiveis() {
  const tipo = tipoEscolhido();
  const motivo = formulario.motivo_perda.value;
  document.querySelector("#explicacao-do-tipo").textContent = EXPLICACOES[tipo];
  document.querySelector("#parte-da-perda").hidden = tipo !== "perda";
  document.querySelector("#parte-do-ajuste").hidden = tipo !== "ajuste";
  document.querySelector("#parte-da-correcao").hidden = tipo !== "ajuste";
  const observacaoObrigatoria = tipo === "ajuste" || (tipo === "perda" && motivo === "outro");
  document.querySelector("#observacao-obrigatoria").textContent = observacaoObrigatoria ? "obrigatória" : "opcional";
  formulario.observacao.required = observacaoObrigatoria;

  // Erros de campos que sumiram (ou deixaram de ser obrigatórios) não valem mais.
  for (const parte of formulario.querySelectorAll("[data-campo][hidden]")) {
    marcarCampo(parte, "");
  }
  if (!observacaoObrigatoria) {
    marcarCampo(formulario.querySelector('[data-campo="observacao"]'), "");
  }
}

// --- Registrar -----------------------------------------------------------

async function registrar(evento) {
  evento.preventDefault();
  if (salvando) return;
  limparErros(formulario);
  mostrarMensagem(avisoDoFormulario, "");
  mostrarMensagem(avisoDeSucesso, "");

  const dados = lerFormulario();
  if (!dados) return;

  salvando = true;
  botaoRegistrar.disabled = true;
  let registrada;
  try {
    registrada = await chamarApi("/api/movimentacoes", { metodo: "POST", dados });
  } catch (erro) {
    const semCampo = mostrarErrosNosCampos(formulario, erro.erros);
    const temErroNosCampos = erro.erros.length > semCampo.length;
    // Ex.: "Estoque insuficiente: o produto 'X' tem 3 unidade(s)..." (vem sem campo).
    mostrarMensagem(avisoDoFormulario, temErroNosCampos ? "Confira os campos destacados." : erro.message);
    return;
  } finally {
    salvando = false;
    botaoRegistrar.disabled = false;
  }

  mostrarMensagem(avisoDeSucesso, mensagemDeSucesso(registrada));
  // Limpa só o que muda de um lançamento para o outro: produto e tipo ficam,
  // para agilizar vários lançamentos seguidos.
  formulario.quantidade.value = "";
  formulario.observacao.value = "";
  formulario.movimentacao_corrigida_id.value = "";
  for (const opcao of formulario.motivo_perda) opcao.checked = false;
  atualizarCamposVisiveis();
  buscaProduto.focus(); // pronto para o próximo produto (antes de recarregar as listas)
  await Promise.all([carregarProdutos(), carregarRecentes()]);
}

/** Ex.: "Saída de 3 unidade(s) de "Cabo" registrada. Estoque agora: 7." */
function mensagemDeSucesso(m) {
  const produto = `"${m.produto.nome}"`;
  const estoque = `Estoque agora: ${m.estoque_apos}.`;
  if (m.tipo === "ajuste") {
    // "Ajuste" é masculino, e o sinal diz se aumentou ou diminuiu.
    return `Ajuste de ${quantidadeComSinal(m.quantidade)} unidade(s) em ${produto} registrado. ${estoque}`;
  }
  return `${NOMES_DOS_TIPOS[m.tipo]} de ${Math.abs(m.quantidade)} unidade(s) de ${produto} registrada. ${estoque}`;
}

/**
 * Lê o formulário no formato da API. Confere antes o que dá para conferir
 * aqui (as mesmas regras da API); devolve null se algo estiver errado.
 */
function lerFormulario() {
  const tipo = tipoEscolhido();
  const motivo = formulario.motivo_perda.value;
  const quantidadeTexto = formulario.quantidade.value.trim();
  const observacao = formulario.observacao.value.trim();
  const correcao = formulario.movimentacao_corrigida_id.value.trim();
  const erros = [];

  if (!seletorProduto.value) erros.push({ campo: "produto_id", mensagem: "escolha o produto" });
  if (!/^\d+$/.test(quantidadeTexto) || Number(quantidadeTexto) < 1) {
    erros.push({ campo: "quantidade", mensagem: "informe um número inteiro maior que zero" });
  } else if (Number(quantidadeTexto) > QUANTIDADE_MAXIMA) {
    erros.push({ campo: "quantidade", mensagem: "a quantidade máxima por movimentação é 1.000.000" });
  }
  if (tipo === "perda" && !motivo) erros.push({ campo: "motivo_perda", mensagem: "escolha o motivo da perda" });
  if (formulario.observacao.required && !observacao) {
    erros.push({
      campo: "observacao",
      mensagem: tipo === "ajuste" ? "explique o motivo do ajuste" : "explique o que aconteceu",
    });
  }
  const correcaoValida = /^\d+$/.test(correcao) && Number(correcao) >= 1 && Number(correcao) <= ID_MAXIMO;
  if (tipo === "ajuste" && correcao && !correcaoValida) {
    erros.push({ campo: "movimentacao_corrigida_id", mensagem: "informe o número da movimentação (veja a lista abaixo)" });
  }
  if (erros.length) {
    mostrarErrosNosCampos(formulario, erros);
    mostrarMensagem(avisoDoFormulario, "Confira os campos destacados.");
    return null;
  }

  // No ajuste, quem usa escolhe "aumentar" ou "diminuir"; a API quer o sinal.
  const diminuir = tipo === "ajuste" && formulario.direcao.value === "diminuir";
  return {
    produto_id: Number(seletorProduto.value),
    tipo,
    quantidade: diminuir ? -Number(quantidadeTexto) : Number(quantidadeTexto),
    motivo_perda: tipo === "perda" ? motivo : null,
    observacao: observacao || null,
    movimentacao_corrigida_id: tipo === "ajuste" && correcao ? Number(correcao) : null,
  };
}

function apagarErroDoCampo(evento) {
  const campo = evento.target.closest("[data-campo]");
  if (campo?.querySelector("[aria-invalid='true']")) {
    marcarCampo(campo, "");
  }
}

// --- Últimas movimentações -----------------------------------------------

async function carregarRecentes() {
  const estePedido = ++ultimoPedidoRecentes;
  try {
    const pagina = await chamarApi("/api/movimentacoes?por_pagina=10");
    if (estePedido !== ultimoPedidoRecentes) return;
    corpoRecentes.replaceChildren(...pagina.itens.map(linhaDaMovimentacao));
    document.querySelector("#recentes-vazio").hidden = pagina.itens.length > 0;
  } catch (erro) {
    if (estePedido === ultimoPedidoRecentes) mostrarMensagem(avisoDaPagina, erro.message);
  }
}

function linhaDaMovimentacao(m) {
  const linha = document.createElement("tr");
  const numero = document.createElement("th");
  numero.scope = "row";
  numero.textContent = `nº ${m.id}`;
  numero.className = "sem-quebra";

  const detalhes = [];
  if (m.motivo_perda) detalhes.push(NOMES_DOS_MOTIVOS[m.motivo_perda]);
  if (m.movimentacao_corrigida_id) detalhes.push(`corrige o nº ${m.movimentacao_corrigida_id}`);
  if (m.observacao) detalhes.push(m.observacao);

  linha.append(
    numero,
    celula("Quando", texto("span", formatarDataHora(m.criado_em), "sem-quebra")),
    celula("Produto", m.produto.nome),
    celula("Tipo", NOMES_DOS_TIPOS[m.tipo]),
    // Cor só no número (não no rótulo do celular): verde entra, vermelho sai.
    celula("Quantidade", texto("span", quantidadeComSinal(m.quantidade), m.quantidade > 0 ? "valor-positivo" : "valor-negativo")),
    celula("Estoque após", String(m.estoque_apos)),
    celula("Feita por", m.usuario.nome),
    celula("Detalhes", detalhes.join(" · ") || "—"),
  );
  return linha;
}
