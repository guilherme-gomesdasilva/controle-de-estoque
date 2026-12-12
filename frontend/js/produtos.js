// Tela de produtos: lista com filtros, cadastro e edição.

import { chamarApi } from "./api.js";
import { centavosParaTexto, formatarReais, reaisParaCentavos } from "./dinheiro.js";
import { limparErros, marcarCampo, mostrarErrosNosCampos } from "./formulario.js";
import { iniciarPaginaProtegida, mostrarMensagem } from "./pagina.js";

const filtros = document.querySelector("#filtros");
const seletorCategoria = document.querySelector("#filtro-categoria");
const corpoDaTabela = document.querySelector("#linhas");
const listaVazia = document.querySelector("#lista-vazia");
const avisoDaPagina = document.querySelector("#aviso-da-pagina");
const avisoDeSucesso = document.querySelector("#aviso-de-sucesso");

const dialogo = document.querySelector("#dialogo-produto");
const formulario = document.querySelector("#formulario-produto");
const avisoDoFormulario = document.querySelector("#aviso-do-formulario");
const botaoSalvar = document.querySelector("#botao-salvar");
const botaoCancelar = document.querySelector("#botao-cancelar");
const botaoNovo = document.querySelector("#botao-novo");

// Produto em edição (null = cadastrando um novo).
let produtoEmEdicao = null;
// true enquanto o servidor ainda não respondeu ao Salvar: a janela não fecha.
let salvando = false;
// Número do último pedido da lista: respostas de pedidos antigos são ignoradas.
let ultimoPedidoDaLista = 0;

if (await iniciarPaginaProtegida()) {
  filtros.addEventListener("submit", (evento) => {
    evento.preventDefault();
    carregarProdutos();
  });
  botaoNovo.addEventListener("click", () => abrirFormulario(null));
  formulario.addEventListener("submit", salvar);
  botaoCancelar.addEventListener("click", () => dialogo.close());
  // Esc (ou o gesto de voltar no celular) pede para fechar: recusa enquanto salva.
  dialogo.addEventListener("cancel", (evento) => {
    if (salvando) evento.preventDefault();
  });
  await Promise.all([carregarCategorias(), carregarProdutos()]);
}

// --- Lista ---------------------------------------------------------------

async function carregarProdutos() {
  const dados = new FormData(filtros);
  const parametros = new URLSearchParams();
  if (dados.get("busca").trim()) parametros.set("busca", dados.get("busca").trim());
  if (dados.get("categoria")) parametros.set("categoria", dados.get("categoria"));
  if (!dados.get("mostrar_desativados")) parametros.set("ativo", "true");

  // Se a pessoa filtrar de novo antes da resposta chegar, a resposta mais
  // lenta (e mais velha) não pode substituir a lista mais nova.
  const estePedido = ++ultimoPedidoDaLista;
  try {
    const produtos = await chamarApi(`/api/produtos?${parametros}`);
    if (estePedido !== ultimoPedidoDaLista) return;
    mostrarMensagem(avisoDaPagina, "");
    corpoDaTabela.replaceChildren(...produtos.map(linhaDoProduto));
    listaVazia.hidden = produtos.length > 0;
  } catch (erro) {
    if (estePedido === ultimoPedidoDaLista) mostrarMensagem(avisoDaPagina, erro.message);
  }
}

/** Monta a linha da tabela. Sempre com textContent: nome nenhum vira HTML. */
function linhaDoProduto(produto) {
  const linha = document.createElement("tr");
  if (!produto.ativo) linha.classList.add("desativado");

  const nome = document.createElement("th");
  nome.scope = "row";
  nome.append(texto("span", produto.nome), texto("span", produto.codigo_interno, "detalhe"));

  const estoque = celula("Estoque", String(produto.estoque_atual));
  // Desativados não entram nos alertas de reposição, então não ganham a etiqueta.
  if (produto.ativo && produto.abaixo_do_minimo) {
    estoque.append(texto("span", `abaixo do mínimo (${produto.estoque_minimo})`, "etiqueta etiqueta-alerta"));
  }

  const botaoEditar = texto("button", "Editar", "botao botao-secundario botao-pequeno");
  botaoEditar.type = "button";
  botaoEditar.dataset.idProduto = produto.id; // para devolver o foco depois de salvar
  // Nome escondido para leitor de tela: "Editar Cabo USB-C", e não só "Editar".
  botaoEditar.append(texto("span", ` ${produto.nome}`, "visualmente-escondido"));
  botaoEditar.addEventListener("click", () => abrirFormulario(produto));
  const acoes = document.createElement("td");
  acoes.append(botaoEditar);

  linha.append(
    nome,
    celula("Categoria", produto.categoria),
    celula("Preço", formatarReais(produto.preco_venda_centavos)),
    estoque,
    celula("Situação", produto.ativo ? "Ativo" : "Desativado"),
    acoes,
  );
  return linha;
}

function celula(rotulo, conteudo) {
  const td = document.createElement("td");
  // No celular, a tabela vira cartões sem cabeçalho: este rótulo ("Preço: ")
  // aparece antes do valor. Em tela larga, o CSS o esconde (o cabeçalho já diz).
  td.append(texto("span", `${rotulo}: `, "rotulo-celular"), conteudo);
  return td;
}

function texto(tag, conteudo, classe = "") {
  const elemento = document.createElement(tag);
  elemento.textContent = conteudo;
  if (classe) elemento.className = classe;
  return elemento;
}

async function carregarCategorias() {
  try {
    const categorias = await chamarApi("/api/produtos/categorias");
    const escolhida = seletorCategoria.value;
    seletorCategoria.replaceChildren(new Option("Todas", ""), ...categorias.map((c) => new Option(c, c)));
    seletorCategoria.value = categorias.includes(escolhida) ? escolhida : "";
    document.querySelector("#categorias-usadas").replaceChildren(...categorias.map((c) => new Option(c)));
  } catch (erro) {
    mostrarMensagem(avisoDaPagina, erro.message);
  }
}

// --- Formulário ----------------------------------------------------------

function abrirFormulario(produto) {
  produtoEmEdicao = produto;
  formulario.reset();
  limparErros(formulario);
  mostrarMensagem(avisoDoFormulario, "");
  mostrarMensagem(avisoDeSucesso, "");
  botaoSalvar.disabled = false;

  document.querySelector("#titulo-dialogo").textContent = produto ? "Editar produto" : "Novo produto";
  document.querySelector("#parte-da-edicao").hidden = !produto;
  if (produto) {
    formulario.nome.value = produto.nome;
    formulario.categoria.value = produto.categoria;
    formulario.codigo_interno.value = produto.codigo_interno;
    formulario.ean.value = produto.ean ?? "";
    formulario.custo.value = centavosParaTexto(produto.custo_centavos);
    formulario.preco_venda.value = centavosParaTexto(produto.preco_venda_centavos);
    formulario.estoque_minimo.value = produto.estoque_minimo;
    formulario.ativo.checked = produto.ativo;
    document.querySelector("#estoque-atual").textContent = produto.estoque_atual;
  } else {
    formulario.estoque_minimo.value = "0";
  }
  dialogo.showModal();
}

async function salvar(evento) {
  evento.preventDefault();
  if (salvando) return; // Enter apertado duas vezes: o primeiro envio basta
  limparErros(formulario);
  mostrarMensagem(avisoDoFormulario, "");

  const dados = lerFormulario();
  if (!dados) {
    return; // os erros já estão nos campos
  }

  // Enquanto o servidor não responde, a janela não fecha nem aceita outro envio.
  salvando = true;
  botaoSalvar.disabled = true;
  botaoCancelar.disabled = true;
  const editando = produtoEmEdicao; // guardado aqui: não muda durante a espera
  let salvo;
  try {
    salvo = editando
      ? await chamarApi(`/api/produtos/${editando.id}`, { metodo: "PUT", dados })
      : await chamarApi("/api/produtos", { metodo: "POST", dados });
  } catch (erro) {
    const semCampo = mostrarErrosNosCampos(formulario, erro.erros);
    const temErroNosCampos = erro.erros.length > semCampo.length;
    mostrarMensagem(avisoDoFormulario, temErroNosCampos ? "Confira os campos destacados." : erro.message);
    return;
  } finally {
    salvando = false;
    botaoSalvar.disabled = false;
    botaoCancelar.disabled = false;
  }

  dialogo.close();
  mostrarMensagem(avisoDeSucesso, `Produto "${salvo.nome}" ${editando ? "atualizado" : "cadastrado"}.`);
  // Categorias primeiro: se o filtro de categoria mudar, a lista já usa o novo.
  await carregarCategorias();
  await carregarProdutos();
  // A lista foi refeita, e o botão que abriu a janela não existe mais:
  // o foco vai para o botão Editar do produto salvo (ou para Novo produto).
  const botaoDoProduto = corpoDaTabela.querySelector(`button[data-id-produto="${salvo.id}"]`);
  (botaoDoProduto ?? botaoNovo).focus();
}

/**
 * Lê o formulário no formato da API (dinheiro em centavos).
 * Confere antes o que dá para conferir aqui; devolve null se algo estiver errado.
 */
function lerFormulario() {
  const erros = [];
  const exigir = (campo, valor) => {
    if (!valor) erros.push({ campo, mensagem: "preencha este campo" });
  };
  const nome = formulario.nome.value.trim();
  const categoria = formulario.categoria.value.trim();
  const codigo = formulario.codigo_interno.value.trim();
  exigir("nome", nome);
  exigir("categoria", categoria);
  exigir("codigo_interno", codigo);

  const custo = reaisParaCentavos(formulario.custo.value);
  const preco = reaisParaCentavos(formulario.preco_venda.value);
  if (custo === null) erros.push({ campo: "custo_centavos", mensagem: "use um valor como 12,50" });
  if (preco === null) erros.push({ campo: "preco_venda_centavos", mensagem: "use um valor como 12,50" });

  const minimo = formulario.estoque_minimo.value;
  if (!/^\d+$/.test(minimo)) {
    erros.push({ campo: "estoque_minimo", mensagem: "use um número inteiro, 0 ou mais" });
  }

  if (erros.length) {
    mostrarErrosNosCampos(formulario, erros);
    mostrarMensagem(avisoDoFormulario, "Confira os campos destacados.");
    return null;
  }

  const dados = {
    nome,
    categoria,
    codigo_interno: codigo,
    ean: formulario.ean.value.trim() || null,
    custo_centavos: custo,
    preco_venda_centavos: preco,
    estoque_minimo: Number(minimo),
  };
  if (produtoEmEdicao) {
    dados.ativo = formulario.ativo.checked;
  }
  return dados;
}

// Ao digitar de novo num campo com erro, a mensagem some.
formulario.addEventListener("input", (evento) => {
  const campo = evento.target.closest("[data-campo]");
  if (campo && evento.target.getAttribute("aria-invalid") === "true") {
    marcarCampo(campo, "");
  }
});
