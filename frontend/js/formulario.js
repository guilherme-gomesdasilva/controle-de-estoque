// Mostra os erros de um formulário ao lado de cada campo.
//
// Cada campo fica dentro de um <div class="campo" data-campo="nome_na_api">,
// com um <p class="erro-do-campo"> para a mensagem. Quando a API recusa os
// dados (erro 422), ela diz o campo e a mensagem de cada problema; aqui
// colocamos cada mensagem no lugar certo.

/** Apaga todas as mensagens de erro do formulário. */
export function limparErros(formulario) {
  for (const campo of formulario.querySelectorAll("[data-campo]")) {
    marcarCampo(campo, "");
  }
}

/**
 * Mostra os erros [{ campo, mensagem }] nos campos correspondentes e põe o
 * cursor no primeiro deles.
 *
 * Devolve as mensagens que não têm campo na tela (para mostrar num aviso geral).
 */
export function mostrarErrosNosCampos(formulario, erros) {
  const semCampo = [];
  let primeiro = null;
  for (const { campo, mensagem } of erros) {
    const elemento = formulario.querySelector(`[data-campo="${CSS.escape(campo)}"]`);
    if (!elemento) {
      semCampo.push(mensagem);
      continue;
    }
    marcarCampo(elemento, primeiraLetraMaiuscula(mensagem) + ".");
    primeiro ??= elemento.querySelector("input, select, textarea");
  }
  primeiro?.focus();
  return semCampo;
}

/** Mostra (ou apaga, com texto vazio) o erro de um campo. */
export function marcarCampo(elementoDoCampo, mensagem) {
  const erro = elementoDoCampo.querySelector(".erro-do-campo");
  erro.textContent = mensagem;
  // Normalmente há uma entrada só; num grupo de opções (rádios), todas são
  // marcadas, para o leitor de tela avisar o erro em qualquer uma delas.
  for (const entrada of elementoDoCampo.querySelectorAll("input, select, textarea")) {
    // aria-invalid + aria-describedby: o leitor de tela diz que o campo tem
    // erro e lê a mensagem quando o cursor chega nele.
    entrada.setAttribute("aria-invalid", String(Boolean(mensagem)));
    const descricoes = (entrada.getAttribute("aria-describedby") ?? "").split(" ").filter((id) => id && id !== erro.id);
    if (mensagem) {
      descricoes.push(erro.id);
    }
    if (descricoes.length) {
      entrada.setAttribute("aria-describedby", descricoes.join(" "));
    } else {
      entrada.removeAttribute("aria-describedby");
    }
  }
}

function primeiraLetraMaiuscula(texto) {
  return texto.charAt(0).toUpperCase() + texto.slice(1);
}
