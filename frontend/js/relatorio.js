// Tela do relatório do mês: escolhe mês e ano e baixa a planilha do Excel.

import { ErroDaApi, baixarArquivo } from "./api.js";
import { limparErros, mostrarErrosNosCampos } from "./formulario.js";
import { iniciarPaginaProtegida, mostrarMensagem } from "./pagina.js";

const formulario = document.querySelector("#formulario-relatorio");
const botaoBaixar = document.querySelector("#botao-baixar");
const avisoDoFormulario = document.querySelector("#aviso-do-formulario");
const avisoDeSucesso = document.querySelector("#aviso-de-sucesso");
// Região sempre presente (e invisível) para o leitor de tela ouvir "Gerando relatório…".
const andamento = document.querySelector("#andamento");

let baixando = false;

if (await iniciarPaginaProtegida()) {
  marcarMesAtual();
  formulario.addEventListener("submit", baixar);
}

/** Começa no mês de hoje, no horário de Brasília (o mesmo que o relatório usa). */
function marcarMesAtual() {
  const partes = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/Sao_Paulo",
    year: "numeric",
    month: "numeric",
  }).formatToParts(new Date());
  const valor = (tipo) => partes.find((parte) => parte.type === tipo).value;
  formulario.mes.value = valor("month");
  formulario.ano.value = valor("year");
}

async function baixar(evento) {
  evento.preventDefault();
  if (baixando) return;
  limparErros(formulario);
  mostrarMensagem(avisoDoFormulario, "");
  mostrarMensagem(avisoDeSucesso, "");

  const ano = formulario.ano.value.trim();
  if (!/^\d{4}$/.test(ano) || Number(ano) < 2000 || Number(ano) > 2100) {
    mostrarErrosNosCampos(formulario, [{ campo: "ano", mensagem: "informe um ano entre 2000 e 2100" }]);
    return;
  }
  // Guardados agora: se a pessoa trocar o mês enquanto espera, a mensagem
  // continua falando do mês que foi pedido.
  const mes = formulario.mes.value;
  const nomeDoMes = formulario.mes.selectedOptions[0].textContent;

  baixando = true;
  botaoBaixar.disabled = true;
  botaoBaixar.textContent = "Gerando relatório…";
  andamento.textContent = "Gerando relatório…";
  try {
    const { conteudo, nomeDoArquivo } = await baixarArquivo(`/api/relatorios/mensal?ano=${ano}&mes=${mes}`);
    salvarNoComputador(conteudo, nomeDoArquivo);
    // "Iniciado", não "baixado": quem salva o arquivo é o navegador (a pessoa pode cancelar).
    mostrarMensagem(avisoDeSucesso, `Download do relatório de ${nomeDoMes} de ${ano} iniciado (${nomeDoArquivo}).`);
  } catch (erro) {
    if (!(erro instanceof ErroDaApi)) {
      // Falha do próprio navegador ao preparar o arquivo, não da API.
      mostrarMensagem(avisoDoFormulario, "Não foi possível preparar o download. Tente de novo.");
      return;
    }
    const semCampo = mostrarErrosNosCampos(formulario, erro.erros);
    mostrarMensagem(avisoDoFormulario, semCampo.length || !erro.erros.length ? erro.message : "Confira os campos destacados.");
  } finally {
    baixando = false;
    botaoBaixar.disabled = false;
    botaoBaixar.textContent = "Baixar relatório (.xlsx)";
    andamento.textContent = "";
  }
}

/**
 * Entrega o arquivo ao navegador como um download comum.
 *
 * O arquivo já está na memória (veio pelo fetch). Cria-se um endereço
 * temporário para ele (blob:) e um link com "download", que é "clicado"
 * pelo código. Depois o endereço é liberado para não ocupar memória.
 */
function salvarNoComputador(conteudo, nomeDoArquivo) {
  const endereco = URL.createObjectURL(conteudo);
  const link = document.createElement("a");
  link.href = endereco;
  link.download = nomeDoArquivo;
  link.click();
  // Um instante depois: alguns navegadores ainda leem o endereço logo após o clique.
  setTimeout(() => URL.revokeObjectURL(endereco), 1000);
}
