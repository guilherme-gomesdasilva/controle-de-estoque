// Partes comuns a todas as páginas que exigem login.

import { chamarApi, irParaLogin } from "./api.js";

/**
 * Confere o login e prepara o cabeçalho (nome do usuário e botão Sair).
 *
 * O conteúdo da página começa escondido (atributo hidden nos elementos
 * marcados com data-so-com-login) e só aparece depois que a API confirma o login. Assim, quem não está logado não
 * vê a página "piscar" antes de ir para o login.
 *
 * Devolve o usuário logado ({ id, nome_usuario, nome }), ou null se a página
 * não pôde abrir (sem login: já está indo para o login; outro erro: o aviso
 * já está na tela). Use assim:
 *
 *   const usuario = await iniciarPaginaProtegida();
 *   if (usuario) { ...resto da página... }
 */
export async function iniciarPaginaProtegida() {
  // As duas perguntas vão juntas ao servidor (uma não espera a outra).
  const ehDemonstracao = chamarApi("/api/demo").then(
    (resposta) => resposta.ativa,
    () => false, // sem resposta: segue como site normal
  );
  let usuario;
  try {
    usuario = await chamarApi("/api/auth/eu"); // sem login: vai para a tela de login
  } catch (erro) {
    if (erro.status !== 401) {
      mostrarErroDaPagina(erro.message); // ex.: servidor fora do ar
    }
    return null;
  }

  for (const elemento of document.querySelectorAll("[data-nome-do-usuario]")) {
    elemento.textContent = usuario.nome; // textContent (e não innerHTML): o texto nunca vira HTML
  }
  document.querySelector("#botao-sair")?.addEventListener("click", sair);
  // A faixa entra ANTES de a página aparecer: assim nada "pula" na tela.
  // Mas a página não fica presa esperando: se a resposta demorar mais que
  // 1,5 s, ela aparece e a faixa entra quando a resposta chegar.
  const aindaSemResposta = Symbol("ainda sem resposta");
  const limite = new Promise((resolver) => setTimeout(() => resolver(aindaSemResposta), 1500));
  const resposta = await Promise.race([ehDemonstracao, limite]);
  if (resposta === aindaSemResposta) {
    ehDemonstracao.then((ativa) => ativa && mostrarFaixaDaDemonstracao());
  } else if (resposta) {
    mostrarFaixaDaDemonstracao();
  }
  for (const elemento of document.querySelectorAll("[data-so-com-login]")) {
    elemento.hidden = false;
  }
  return usuario;
}

// Menu: no celular, a lista de telas é um popover (abre pelo botão "Menu");
// em tela larga, fica sempre à mostra na barra lateral e deixa de ser
// popover. O CSS cuida da aparência; aqui só acertamos o atributo, para que
// leitores de tela e o teclado tratem a lista do jeito certo em cada caso.
// A largura é a mesma do @media da barra lateral em estilo.css.
const telaLarga = matchMedia("(min-width: 64rem)");

function ajustarMenu() {
  const lista = document.querySelector("#lista-menu");
  if (!lista) {
    return; // página sem menu (login)
  }
  if (telaLarga.matches) {
    lista.removeAttribute("popover");
  } else {
    // A janela estreitou com o foco do teclado num link do menu: a lista vai
    // se fechar, então o foco passa para o botão "Menu" em vez de se perder.
    const focoNoMenu = lista.contains(document.activeElement);
    lista.setAttribute("popover", "auto");
    if (focoNoMenu) {
      document.querySelector(".botao-menu").focus();
    }
  }
}

ajustarMenu();
telaLarga.addEventListener("change", ajustarMenu);

// Ao voltar para esta página pelo botão "Voltar" do navegador, ela pode vir
// da memória, exatamente como estava (inclusive depois de Sair). Recarregar
// faz o login ser conferido de novo.
addEventListener("pageshow", (evento) => {
  if (evento.persisted) {
    location.reload();
  }
});

async function sair(evento) {
  const botao = evento.currentTarget;
  botao.disabled = true;
  try {
    await chamarApi("/api/auth/logout", { metodo: "POST" });
    irParaLogin(); // só depois que o servidor confirmou que apagou a sessão
  } catch (erro) {
    // A sessão continua ativa: avisa e deixa tentar de novo.
    mostrarErroDaPagina(`Não foi possível sair. ${erro.message}`);
    botao.disabled = false;
  }
}

/** Aviso, no alto do conteúdo, de que este site é a demonstração. */
function mostrarFaixaDaDemonstracao() {
  const faixa = document.createElement("p");
  faixa.className = "faixa-demonstracao";
  faixa.textContent =
    "Demonstração com dados de exemplo: fique à vontade para testar. " +
    "Tudo volta ao início sozinho depois de um tempo sem uso.";
  document.querySelector("main")?.prepend(faixa);
}

/** Erro geral da página (ex.: servidor fora do ar), no aviso #aviso-da-pagina. */
function mostrarErroDaPagina(texto) {
  mostrarMensagem(document.querySelector("#aviso-da-pagina"), texto);
}

/**
 * Mostra uma mensagem num aviso (texto vazio apaga).
 *
 * O aviso fica sempre na página (com role="alert") e some pelo CSS quando está
 * vazio. Leitores de tela anunciam quando o TEXTO muda; um aviso que só
 * aparece de repente nem sempre é anunciado.
 */
export function mostrarMensagem(elemento, texto) {
  elemento.textContent = "";
  // Limpa e escreve num instante seguinte: assim a mesma mensagem repetida
  // (ex.: senha errada duas vezes) é anunciada de novo.
  requestAnimationFrame(() => {
    elemento.textContent = texto;
  });
}
