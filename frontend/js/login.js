// Tela de login.

import { chamarApi } from "./api.js";
import { mostrarMensagem } from "./pagina.js";

const formulario = document.querySelector("#formulario-login");
const campoSenha = document.querySelector("#senha");
const botaoMostrarSenha = document.querySelector("#mostrar-senha");
const botaoEntrar = document.querySelector("#botao-entrar");
const aviso = document.querySelector("#aviso");

let jaEnviou = false;

// Quem já está logado não precisa ver o login: vai direto para o destino.
// (Se a pessoa já clicou em Entrar, deixa o envio decidir.)
chamarApi("/api/auth/eu", { irParaLoginSe401: false })
  .then(() => {
    if (!jaEnviou) {
      location.replace(destinoDepoisDoLogin());
    }
  })
  .catch(() => {}); // não está logado (ou servidor fora do ar): fica na tela de login

formulario.addEventListener("submit", async (evento) => {
  evento.preventDefault(); // quem envia é o JavaScript, em JSON
  jaEnviou = true;
  mostrarMensagem(aviso, "");
  botaoEntrar.disabled = true; // evita enviar duas vezes com clique duplo

  const dados = Object.fromEntries(new FormData(formulario));
  try {
    // Aqui o 401 é "senha errada", não "sessão terminou": não redireciona.
    await chamarApi("/api/auth/login", { metodo: "POST", dados, irParaLoginSe401: false });
    location.replace(destinoDepoisDoLogin());
  } catch (erro) {
    mostrarMensagem(aviso, erro.message);
    campoSenha.focus();
    campoSenha.select(); // facilita digitar a senha de novo
    botaoEntrar.disabled = false;
  }
});

botaoMostrarSenha.addEventListener("click", () => {
  const mostrar = campoSenha.type === "password";
  campoSenha.type = mostrar ? "text" : "password";
  // O texto do botão fica fixo; "aria-pressed" diz ao leitor de tela se está ligado.
  botaoMostrarSenha.setAttribute("aria-pressed", String(mostrar));
});

/**
 * Página para onde ir depois do login: a que a pessoa tentou abrir
 * (?voltar=...) ou a inicial.
 *
 * Segurança: só aceita endereços DESTE site. Sem isso, um link como
 * /login.html?voltar=https://site-falso.com levaria a pessoa, logo depois do
 * login, para um site que imita este (golpe conhecido como "open redirect").
 */
function destinoDepoisDoLogin() {
  const voltar = new URLSearchParams(location.search).get("voltar");
  if (!voltar) {
    return "/";
  }
  let destino;
  let caminho;
  try {
    destino = new URL(voltar, location.origin);
    caminho = decodeURIComponent(destino.pathname).toLowerCase();
  } catch {
    return "/"; // endereço malformado
  }
  const ehDesteSite = destino.origin === location.origin && ["http:", "https:"].includes(destino.protocol);
  const ehOLogin = caminho.endsWith("/login.html");
  if (!ehDesteSite || ehOLogin) {
    return "/";
  }
  // O endereço completo (href), já conferido. Devolver só o caminho seria
  // arriscado: um caminho começando com "//" é lido como OUTRO site.
  return destino.href;
}
