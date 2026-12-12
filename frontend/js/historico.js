// Tela de histórico: movimentações com filtros (período, produto e tipo) e páginas.

import { chamarApi } from "./api.js";
import { linhaDaMovimentacao } from "./linha-movimentacao.js";
import { iniciarPaginaProtegida, mostrarMensagem } from "./pagina.js";

const POR_PAGINA = 50;
const PAGINA_MAXIMA = 100_000; // limite da API
const FILTROS = ["data_inicio", "data_fim", "produto_id", "tipo"];

const filtros = document.querySelector("#filtros");
const avisoDosFiltros = document.querySelector("#aviso-dos-filtros");
const avisoDaPagina = document.querySelector("#aviso-da-pagina");
const resumo = document.querySelector("#resumo");
const paginacao = document.querySelector(".paginacao");
const botaoAnterior = document.querySelector("#pagina-anterior");
const botaoSeguinte = document.querySelector("#pagina-seguinte");
const caixaTabela = document.querySelector("#caixa-tabela");

// Filtros e página da lista que está na tela. "Anterior" e "Próxima" usam
// estes filtros, e não o que estiver digitado nos campos sem clicar em Filtrar.
let filtrosDaLista = new URLSearchParams();
let paginaAtual = 1;
// Número da última consulta: respostas de consultas antigas são ignoradas.
let ultimaConsulta = 0;

if (await iniciarPaginaProtegida()) {
  filtros.addEventListener("submit", (evento) => {
    evento.preventDefault();
    filtrar();
  });
  document.querySelector("#botao-limpar").addEventListener("click", () => {
    filtros.reset();
    filtrar();
  });
  botaoAnterior.addEventListener("click", () => mudarDePagina(paginaAtual - 1));
  botaoSeguinte.addEventListener("click", () => mudarDePagina(paginaAtual + 1));

  // A lista de produtos precisa existir antes de aplicar o ?produto_id= do endereço.
  await carregarProdutos();
  const pagina = lerFiltrosDoEndereco();
  const erro = erroNasDatas(); // ex.: link com as datas invertidas
  if (erro) mostrarMensagem(avisoDosFiltros, erro);
  else await consultar(filtrosDosCampos(), pagina);
}

/** Todos os produtos, inclusive os desativados: eles também têm histórico. */
async function carregarProdutos() {
  try {
    const produtos = await chamarApi("/api/produtos");
    filtros.produto_id.append(
      ...produtos.map((p) => new Option(`${p.nome} (${p.codigo_interno})${p.ativo ? "" : " · desativado"}`, String(p.id))),
    );
  } catch (erro) {
    mostrarMensagem(avisoDaPagina, erro.message);
  }
}

/** Preenche os filtros com o que veio no endereço; devolve a página pedida. */
function lerFiltrosDoEndereco() {
  const endereco = new URLSearchParams(location.search);
  for (const nome of FILTROS) {
    if (endereco.has(nome)) filtros[nome].value = endereco.get(nome);
  }

  // Produto que não está na lista (a lista não carregou, ou o link é de um
  // produto que não existe): em vez de trocar por "Todos" sem avisar, o filtro
  // continua, com uma opção provisória. Se não existir, a busca não acha nada.
  const produtoPedido = endereco.get("produto_id") ?? "";
  if (/^[1-9]\d{0,9}$/.test(produtoPedido) && filtros.produto_id.value !== produtoPedido) {
    filtros.produto_id.append(new Option(`Produto nº ${produtoPedido}`, produtoPedido));
    filtros.produto_id.value = produtoPedido;
  }
  // Outros valores que não existem nas listas (ex.: ?tipo=xyz) deixariam a
  // lista em branco: voltam para "Todos". Uma data mal escrita o campo já ignora.
  for (const lista of [filtros.produto_id, filtros.tipo]) {
    if (lista.selectedIndex === -1) lista.value = "";
  }

  // Só aceita "2", não "1e3", " 2" nem "-1".
  const pagina = endereco.get("pagina") ?? "";
  return /^\d+$/.test(pagina) && Number(pagina) >= 1 ? Math.min(Number(pagina), PAGINA_MAXIMA) : 1;
}

/** Confere as datas antes de perguntar ao servidor; devolve a mensagem de erro ou "". */
function erroNasDatas() {
  const { data_inicio: inicio, data_fim: fim } = filtros;
  // badInput: a pessoa começou a digitar a data mas não terminou (ex.: 31/02/2026).
  if (inicio.validity.badInput || fim.validity.badInput) return "Complete ou apague a data.";
  if (!inicio.checkValidity() || !fim.checkValidity()) return "Escolha datas entre 2000 e 2100.";
  // Datas no formato AAAA-MM-DD podem ser comparadas como texto.
  if (inicio.value && fim.value && inicio.value > fim.value) {
    return "A data final não pode ser anterior à data inicial.";
  }
  return "";
}

function filtrosDosCampos() {
  const parametros = new URLSearchParams();
  for (const nome of FILTROS) {
    if (filtros[nome].value) parametros.set(nome, filtros[nome].value);
  }
  return parametros;
}

/** Botão Filtrar (ou Limpar): confere as datas e busca a página 1. */
async function filtrar() {
  const erro = erroNasDatas();
  if (erro) {
    ultimaConsulta++; // uma resposta ainda a caminho não deve mais aparecer
    esconderResultados();
    mostrarMensagem(avisoDosFiltros, erro);
    return;
  }
  await consultar(filtrosDosCampos(), 1);
}

/**
 * Pede uma página à API e mostra o resultado.
 * Devolve true se esta consulta é a que ficou na tela.
 */
async function consultar(filtrosDaConsulta, pagina) {
  const estaConsulta = ++ultimaConsulta;
  const parametros = new URLSearchParams(filtrosDaConsulta);
  parametros.set("pagina", pagina);
  parametros.set("por_pagina", POR_PAGINA);

  let resposta;
  try {
    resposta = await chamarApi(`/api/movimentacoes?${parametros}`);
  } catch (erro) {
    if (estaConsulta !== ultimaConsulta) return false;
    // Não deixa na tela uma lista que não corresponde mais aos filtros.
    esconderResultados();
    mostrarMensagem(avisoDosFiltros, erro.message);
    return false;
  }
  if (estaConsulta !== ultimaConsulta) return false; // chegou atrasada: já há uma mais nova

  const totalDePaginas = Math.max(1, Math.ceil(resposta.total / POR_PAGINA));
  if (pagina > totalDePaginas) {
    // Ex.: link guardado com ?pagina=9, mas agora só há 3 páginas.
    return consultar(filtrosDaConsulta, totalDePaginas);
  }

  filtrosDaLista = filtrosDaConsulta;
  paginaAtual = pagina;
  guardarNoEndereco();
  mostrarMensagem(avisoDosFiltros, "");
  mostrar(resposta, totalDePaginas);
  return true;
}

/**
 * Guarda os filtros no endereço (?produto_id=5&pagina=2): dá para recarregar
 * ou guardar o link sem perder a busca. replaceState troca o endereço sem
 * criar um passo novo no botão "voltar" a cada busca.
 */
function guardarNoEndereco() {
  const parametros = new URLSearchParams(filtrosDaLista);
  if (paginaAtual > 1) parametros.set("pagina", paginaAtual);
  history.replaceState(null, "", `${location.pathname}${parametros.size ? `?${parametros}` : ""}`);
}

function mostrar(resposta, totalDePaginas) {
  document.querySelector("#linhas").replaceChildren(...resposta.itens.map(linhaDaMovimentacao));
  caixaTabela.hidden = resposta.total === 0;

  if (resposta.total === 0) {
    resumo.textContent = "Nenhuma movimentação encontrada com esses filtros.";
  } else {
    const plural = resposta.total === 1 ? "movimentação encontrada" : "movimentações encontradas";
    resumo.textContent = `${resposta.total.toLocaleString("pt-BR")} ${plural}.`;
  }

  paginacao.hidden = totalDePaginas <= 1;
  document.querySelector("#numero-da-pagina").textContent = `Página ${paginaAtual} de ${totalDePaginas}`;
  botaoAnterior.disabled = paginaAtual <= 1;
  botaoSeguinte.disabled = paginaAtual >= totalDePaginas;
}

function esconderResultados() {
  caixaTabela.hidden = true;
  paginacao.hidden = true;
  resumo.textContent = "";
}

async function mudarDePagina(pagina) {
  const mostrou = await consultar(filtrosDaLista, pagina);
  // A lista nova começa no topo: o foco vai para ela (e não fica num botão
  // que pode ter acabado de ser desativado, como "Próxima" na última página).
  if (mostrou && !caixaTabela.hidden) {
    caixaTabela.focus();
    caixaTabela.scrollIntoView({ block: "start" });
  }
}
