// Ajudante único para conversar com a API.
//
// Todas as páginas usam chamarApi() em vez de fetch() direto. Assim, em um
// lugar só:
// - os dados vão e voltam em JSON;
// - o erro vira uma mensagem em português, pronta para mostrar na tela;
// - se a sessão acabou (erro 401), a pessoa é levada para a tela de login.
//
// O login fica num cookie que o JavaScript não consegue ler (HttpOnly): o
// navegador o envia sozinho em cada pedido. Por isso não há token aqui.

export class ErroDaApi extends Error {
  constructor(mensagem, status, erros = []) {
    super(mensagem);
    this.status = status; // 0 quando nem deu para falar com o servidor
    this.erros = erros; // nos erros 422: [{ campo, mensagem }], um por campo errado
  }
}

/**
 * Faz um pedido à API e devolve a resposta já convertida de JSON.
 *
 * Exemplo: const produtos = await chamarApi("/api/produtos");
 *          await chamarApi("/api/movimentacoes", { metodo: "POST", dados: {...} });
 *
 * Em caso de erro, lança ErroDaApi com a mensagem para mostrar na tela.
 */
export async function chamarApi(caminho, { metodo = "GET", dados, irParaLoginSe401 = true } = {}) {
  const opcoes = { method: metodo, headers: { Accept: "application/json" } };
  if (dados !== undefined) {
    opcoes.headers["Content-Type"] = "application/json";
    opcoes.body = JSON.stringify(dados);
  }

  let resposta;
  try {
    resposta = await fetch(caminho, opcoes);
  } catch {
    // fetch só falha assim quando não houve resposta nenhuma (rede, servidor fora do ar).
    throw new ErroDaApi("Não foi possível falar com o servidor. Confira a conexão e tente de novo.", 0);
  }

  if (resposta.status === 401 && irParaLoginSe401) {
    irParaLogin();
    throw new ErroDaApi("Sua sessão terminou. Faça login de novo.", 401);
  }
  if (!resposta.ok) {
    const { mensagem, erros } = await lerErro(resposta);
    throw new ErroDaApi(mensagem, resposta.status, erros);
  }
  if (resposta.status === 204) {
    return null; // "deu certo, sem conteúdo" (ex.: logout)
  }
  try {
    return await resposta.json();
  } catch {
    throw new ErroDaApi("O servidor mandou uma resposta inesperada. Tente de novo em instantes.", resposta.status);
  }
}

/** Leva para a tela de login, lembrando a página atual para voltar depois. */
export function irParaLogin() {
  const voltar = location.pathname + location.search;
  location.assign(`/login.html?voltar=${encodeURIComponent(voltar)}`);
}

async function lerErro(resposta) {
  // A API responde erros como {"detail": "mensagem em português"}; nos dados
  // inválidos (422) vem também "erros", com o problema de cada campo.
  try {
    const corpo = await resposta.json();
    if (typeof corpo.detail === "string") {
      return { mensagem: corpo.detail, erros: Array.isArray(corpo.erros) ? corpo.erros : [] };
    }
  } catch {
    // A resposta não era JSON (ex.: erro no meio do caminho): usa a mensagem genérica.
  }
  return { mensagem: `Algo deu errado (erro ${resposta.status}). Tente de novo em instantes.`, erros: [] };
}
