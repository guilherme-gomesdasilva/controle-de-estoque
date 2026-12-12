"""Relatório do mês em Excel (.xlsx), com três abas:

1. Resumo: por produto, estoque no início e no fim do mês e o que aconteceu
   no meio (entradas, saídas, perdas, ajustes), mais valor das saídas e custo
   das perdas.
2. Movimentações: todas as movimentações do mês, uma por linha.
3. Perdas por motivo: quantas unidades e quanto custou cada motivo de perda.

O "mês" é no horário da loja (Brasília). Os valores usam os preços e custos
copiados em cada movimentação, ou seja, os da época, não os de hoje.
"""

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO

from openpyxl import Workbook
from openpyxl.cell.cell import ILLEGAL_CHARACTERS_RE, Cell
from openpyxl.styles import Font
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.datas import FUSO_DA_LOJA, inicio_do_dia_em_utc
from app.models import MotivoPerda, Movimentacao, Produto, TipoMovimentacao

NOMES_DOS_MESES = [
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
]
NOMES_DOS_TIPOS = {
    TipoMovimentacao.ENTRADA: "Entrada",
    TipoMovimentacao.SAIDA: "Saída",
    TipoMovimentacao.PERDA: "Perda",
    TipoMovimentacao.AJUSTE: "Ajuste",
}
NOMES_DOS_MOTIVOS = {
    MotivoPerda.DEFEITO: "Defeito",
    MotivoPerda.QUEBRA: "Quebra",
    MotivoPerda.FURTO: "Furto",
    MotivoPerda.VENCIMENTO: "Vencimento",
    MotivoPerda.OUTRO: "Outro",
}

FORMATO_REAIS = '"R$" #,##0.00'
FORMATO_DATA_HORA = "dd/mm/yyyy hh:mm"
NEGRITO = Font(bold=True)


@dataclass
class LinhaResumo:
    """Números de um produto no mês."""

    produto: Produto
    estoque_inicial: int = 0
    entradas: int = 0
    saidas: int = 0
    perdas: int = 0
    ajustes: int = 0  # com sinal: -2 quer dizer que o ajuste tirou 2
    valor_saidas_centavos: int = 0
    custo_perdas_centavos: int = 0

    @property
    def estoque_final(self) -> int:
        # Saídas e perdas são guardadas aqui como números positivos (quanto saiu).
        return self.estoque_inicial + self.entradas - self.saidas - self.perdas + self.ajustes


def periodo_do_mes(ano: int, mes: int) -> tuple[datetime, datetime]:
    """Início do mês e início do mês seguinte, em UTC (use início <= data < fim)."""
    primeiro_dia = date(ano, mes, 1)
    primeiro_dia_seguinte = date(ano + 1, 1, 1) if mes == 12 else date(ano, mes + 1, 1)
    return inicio_do_dia_em_utc(primeiro_dia), inicio_do_dia_em_utc(primeiro_dia_seguinte)


def gerar_relatorio_mensal(sessao: Session, ano: int, mes: int) -> bytes:
    """Monta o arquivo .xlsx do mês e devolve o conteúdo (bytes) para download."""
    inicio, fim = periodo_do_mes(ano, mes)
    movimentacoes = _movimentacoes_do_mes(sessao, inicio, fim)
    resumo = _montar_resumo(sessao, inicio, movimentacoes)

    planilha = Workbook()
    titulo = f"{NOMES_DOS_MESES[mes - 1]} de {ano}"
    _aba_resumo(planilha.active, resumo, titulo)
    _aba_movimentacoes(planilha.create_sheet("Movimentações"), movimentacoes)
    _aba_perdas(planilha.create_sheet("Perdas por motivo"), movimentacoes)

    arquivo = BytesIO()
    planilha.save(arquivo)
    return arquivo.getvalue()


# --- Dados ---------------------------------------------------------------


def _movimentacoes_do_mes(sessao: Session, inicio: datetime, fim: datetime) -> list[Movimentacao]:
    consulta = (
        select(Movimentacao)
        .where(Movimentacao.criado_em >= inicio, Movimentacao.criado_em < fim)
        .order_by(Movimentacao.criado_em, Movimentacao.id)
        .options(selectinload(Movimentacao.produto), selectinload(Movimentacao.usuario))
    )
    return list(sessao.scalars(consulta))


def _montar_resumo(sessao: Session, inicio: datetime, movimentacoes: list[Movimentacao]) -> list[LinhaResumo]:
    """Uma linha por produto: os ativos e também os desativados que se mexeram no mês."""
    # Estoque no início do mês = soma de tudo o que aconteceu ANTES do mês.
    estoque_antes = dict(
        sessao.execute(
            select(Movimentacao.produto_id, func.sum(Movimentacao.quantidade))
            .where(Movimentacao.criado_em < inicio)
            .group_by(Movimentacao.produto_id)
        ).all()
    )
    ids_com_movimento = {m.produto_id for m in movimentacoes}
    produtos = sessao.scalars(
        select(Produto)
        .where(or_(Produto.ativo.is_(True), Produto.id.in_(ids_com_movimento)))
        .order_by(Produto.nome, Produto.id)
    )
    linhas = {p.id: LinhaResumo(produto=p, estoque_inicial=estoque_antes.get(p.id, 0)) for p in produtos}

    for m in movimentacoes:
        linha = linhas[m.produto_id]
        if m.tipo == TipoMovimentacao.ENTRADA:
            linha.entradas += m.quantidade
        elif m.tipo == TipoMovimentacao.SAIDA:
            linha.saidas += -m.quantidade
            linha.valor_saidas_centavos += -m.quantidade * m.preco_unitario_centavos
        elif m.tipo == TipoMovimentacao.PERDA:
            linha.perdas += -m.quantidade
            linha.custo_perdas_centavos += -m.quantidade * m.custo_unitario_centavos
        else:
            linha.ajustes += m.quantidade
    return list(linhas.values())


# --- Abas ----------------------------------------------------------------


def _aba_resumo(aba: Worksheet, resumo: list[LinhaResumo], titulo: str) -> None:
    aba.title = "Resumo"
    _escrever_linha(aba, [f"Relatório de estoque de {titulo}"], negrito=True)
    _escrever_linha(aba, ["Datas no horário de Brasília. Valores com o preço e o custo de cada movimentação."])
    _escrever_linha(aba, [])
    _escrever_linha(aba, [
        "Produto", "Código", "Categoria", "Estoque inicial", "Entradas", "Saídas",
        "Perdas", "Ajustes", "Estoque final", "Valor das saídas", "Custo das perdas",
    ], negrito=True)
    for linha in resumo:
        _escrever_linha(aba, [
            linha.produto.nome, linha.produto.codigo_interno, linha.produto.categoria,
            linha.estoque_inicial, linha.entradas, linha.saidas, linha.perdas, linha.ajustes,
            linha.estoque_final, _reais(linha.valor_saidas_centavos), _reais(linha.custo_perdas_centavos),
        ])
    _escrever_linha(aba, [
        "Total", None, None, None,
        sum(l.entradas for l in resumo), sum(l.saidas for l in resumo),
        sum(l.perdas for l in resumo), sum(l.ajustes for l in resumo), None,
        _reais(sum(l.valor_saidas_centavos for l in resumo)),
        _reais(sum(l.custo_perdas_centavos for l in resumo)),
    ], negrito=True)
    _ajustar_larguras(aba, [30, 14, 16, 15, 10, 10, 10, 10, 14, 17, 17])


def _aba_movimentacoes(aba: Worksheet, movimentacoes: list[Movimentacao]) -> None:
    _escrever_linha(aba, [
        "Data e hora", "Produto", "Código", "Tipo", "Quantidade", "Motivo da perda",
        "Observação", "Estoque após", "Custo unitário", "Preço unitário", "Feita por", "Nº", "Corrige o nº",
    ], negrito=True)
    for m in movimentacoes:
        _escrever_linha(aba, [
            # O Excel não guarda fuso horário: gravamos a hora de Brasília "pura".
            m.criado_em.astimezone(FUSO_DA_LOJA).replace(tzinfo=None),
            m.produto.nome, m.produto.codigo_interno, NOMES_DOS_TIPOS[m.tipo], m.quantidade,
            NOMES_DOS_MOTIVOS[m.motivo_perda] if m.motivo_perda else None, m.observacao,
            m.estoque_apos, _reais(m.custo_unitario_centavos), _reais(m.preco_unitario_centavos),
            m.usuario.nome, m.id, m.movimentacao_corrigida_id,
        ])
    _ajustar_larguras(aba, [17, 30, 14, 10, 12, 16, 40, 13, 15, 15, 20, 8, 13])


def _aba_perdas(aba: Worksheet, movimentacoes: list[Movimentacao]) -> None:
    unidades: dict[MotivoPerda, int] = defaultdict(int)
    custo: dict[MotivoPerda, int] = defaultdict(int)
    for m in movimentacoes:
        if m.tipo == TipoMovimentacao.PERDA:
            unidades[m.motivo_perda] += -m.quantidade
            custo[m.motivo_perda] += -m.quantidade * m.custo_unitario_centavos

    _escrever_linha(aba, ["Motivo", "Unidades perdidas", "Custo das perdas"], negrito=True)
    for motivo, nome in NOMES_DOS_MOTIVOS.items():  # todos os motivos, mesmo os sem perdas
        _escrever_linha(aba, [nome, unidades[motivo], _reais(custo[motivo])])
    _escrever_linha(aba, ["Total", sum(unidades.values()), _reais(sum(custo.values()))], negrito=True)
    _ajustar_larguras(aba, [16, 18, 18])


# --- Ajudantes -----------------------------------------------------------


def _reais(centavos: int) -> Decimal:
    """Centavos -> reais como Decimal (exato: 1990 vira 19.90, sem erro de float).

    Ao salvar, o openpyxl grava o número com até 16 algarismos. Isso cobre com
    folga os valores de uma loja (até trilhões de reais com os centavos certos).
    """
    return Decimal(centavos) / 100


def _escrever_linha(aba: Worksheet, valores: list, negrito: bool = False) -> None:
    """Adiciona uma linha à aba, já com o formato certo de cada célula."""
    aba.append([_nova_celula(aba, valor, negrito) for valor in valores])


def _nova_celula(aba: Worksheet, valor, negrito: bool) -> Cell:
    if isinstance(valor, str):
        # Alguns caracteres de controle invisíveis (ex.: \x0b) são proibidos
        # no formato do Excel: um só deles faria o relatório inteiro falhar.
        # Trocamos por "�". Tabulação e quebra de linha continuam valendo.
        valor = ILLEGAL_CHARACTERS_RE.sub("\ufffd", valor)
    celula = Cell(aba, value=valor)
    if isinstance(valor, str):
        # Segurança: o openpyxl trata texto começando com "=" como FÓRMULA.
        # Uma observação como "=HYPERLINK(...)" viraria um link ou um cálculo
        # ao abrir o arquivo. Forçamos o tipo texto: aparece exatamente
        # como foi digitado.
        celula.data_type = "s"
    elif isinstance(valor, Decimal):
        celula.number_format = FORMATO_REAIS
    elif isinstance(valor, datetime):
        celula.number_format = FORMATO_DATA_HORA
    if negrito:
        celula.font = NEGRITO
    return celula


def _ajustar_larguras(aba: Worksheet, larguras: list[int]) -> None:
    for numero, largura in enumerate(larguras, start=1):
        aba.column_dimensions[aba.cell(row=1, column=numero).column_letter].width = largura
