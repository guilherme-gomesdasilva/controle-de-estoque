// Linha da tabela de movimentações. Usada na lista das últimas
// movimentações (movimentacoes.html) e no histórico (historico.html),
// que têm as mesmas colunas.

import { celula, texto } from "./elementos.js";
import { NOMES_DOS_MOTIVOS, NOMES_DOS_TIPOS, formatarDataHora, quantidadeComSinal } from "./textos.js";

export function linhaDaMovimentacao(m) {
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
