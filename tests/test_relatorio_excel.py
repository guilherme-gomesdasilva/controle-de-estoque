"""Testes do relatório do mês em Excel (/api/relatorios/mensal).

Os testes baixam o arquivo, abrem com o openpyxl e conferem as células.
"""

from datetime import UTC, datetime
from io import BytesIO

import pytest
from openpyxl import load_workbook

from app.datas import FUSO_DA_LOJA
from app.models import MotivoPerda, Movimentacao, Produto, TipoMovimentacao
from app.services.movimentacoes import registrar_movimentacao
from app.services.relatorio_excel import periodo_do_mes

URL = "/api/relatorios/mensal"
ENTRADA, SAIDA, PERDA, AJUSTE = TipoMovimentacao  # na ordem em que o enum foi declarado

CABECALHO_RESUMO = (
    "Produto", "Código", "Categoria", "Estoque inicial", "Entradas", "Saídas",
    "Perdas", "Ajustes", "Estoque final", "Valor das saídas", "Custo das perdas",
)


def utc(*partes) -> datetime:
    return datetime(*partes, tzinfo=UTC)


def reais(texto: str) -> float:
    """Valor em reais como o Excel devolve ao ler o arquivo.

    O relatório grava o valor exato (Decimal, a partir dos centavos), mas o
    formato .xlsx guarda todo número como número comum, e é assim que ele volta
    na leitura. Ex.: reais("59.7") é o que a célula "R$ 59,70" contém.
    """
    return float(texto)


@pytest.fixture
def novo_produto(sessao):
    def criar(codigo="CAB-001", nome="Cabo USB-C", ativo=True) -> Produto:
        produto = Produto(
            nome=nome, categoria="Cabos", codigo_interno=codigo,
            custo_centavos=850, preco_venda_centavos=1990, ativo=ativo,
        )
        sessao.add(produto)
        sessao.commit()
        return produto

    return criar


@pytest.fixture
def gravar(sessao, maria):
    """Grava uma movimentação com a data escolhida.

    O serviço sempre usa a hora atual; aqui gravamos direto para montar meses
    passados. O relatório calcula tudo pelas movimentações, então isso basta.
    """

    def gravar(produto, quando, tipo, quantidade, motivo=None, observacao=None, custo=850, preco=1990):
        movimentacao = Movimentacao(
            produto_id=produto.id, usuario_id=maria.id, tipo=tipo, quantidade=quantidade,
            motivo_perda=motivo, observacao=observacao, criado_em=quando,
            custo_unitario_centavos=custo, preco_unitario_centavos=preco, estoque_apos=0,
        )
        sessao.add(movimentacao)
        sessao.commit()
        return movimentacao

    return gravar


def baixar(cliente, ano=2026, mes=3):
    resposta = cliente.get(URL, params={"ano": ano, "mes": mes})
    assert resposta.status_code == 200, resposta.text
    return load_workbook(BytesIO(resposta.content))


def linhas(aba, a_partir_da=1) -> list[tuple]:
    return list(aba.iter_rows(min_row=a_partir_da, values_only=True))


def resumo_por_codigo(planilha) -> dict[str, dict]:
    """Linhas de produto da aba Resumo, como dicionários (chave: código)."""
    resultado = {}
    for linha in linhas(planilha["Resumo"], a_partir_da=5):
        if linha[0] == "Total":
            break
        resultado[linha[1]] = dict(zip(CABECALHO_RESUMO, linha))
    return resultado


# --- Rota ----------------------------------------------------------------


def test_relatorio_exige_login(cliente):
    resposta = cliente.get(URL, params={"ano": 2026, "mes": 3})

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Faça login para continuar."}


def test_baixa_arquivo_excel_com_nome_do_mes(cliente_logado):
    resposta = cliente_logado.get(URL, params={"ano": 2026, "mes": 3})

    assert resposta.status_code == 200
    assert resposta.headers["content-type"] == "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    assert resposta.headers["content-disposition"] == 'attachment; filename="relatorio-estoque-2026-03.xlsx"'
    planilha = load_workbook(BytesIO(resposta.content))
    assert planilha.sheetnames == ["Resumo", "Movimentações", "Perdas por motivo"]
    assert planilha["Resumo"]["A1"].value == "Relatório de estoque de março de 2026"


@pytest.mark.parametrize(
    "parametros, mensagem",
    [
        ({"ano": 2026, "mes": 13}, "mes: deve ser menor ou igual a 12"),
        ({"ano": 2026, "mes": 0}, "mes: deve ser maior ou igual a 1"),
        ({"ano": 1999, "mes": 1}, "ano: deve ser maior ou igual a 2000"),
        ({"ano": "dois mil", "mes": 1}, "ano: deve ser um número inteiro"),
        ({"ano": 2026}, "mes:"),
    ],
)
def test_ano_e_mes_invalidos_respondem_422_em_portugues(cliente_logado, parametros, mensagem):
    resposta = cliente_logado.get(URL, params=parametros)

    assert resposta.status_code == 422
    assert mensagem in resposta.json()["detail"]


# --- Período do mês ------------------------------------------------------


def test_mes_vai_da_meia_noite_do_dia_1_a_meia_noite_do_mes_seguinte_em_brasilia():
    assert periodo_do_mes(2026, 3) == (utc(2026, 3, 1, 3), utc(2026, 4, 1, 3))
    assert periodo_do_mes(2026, 12) == (utc(2026, 12, 1, 3), utc(2027, 1, 1, 3))


def test_mes_em_que_comecou_o_horario_de_verao():
    # Em 04/11/2018 começou o horário de verão (Brasília passou de -03:00 para
    # -02:00): o mês começa às 03:00 UTC, mas termina às 02:00 UTC de 01/12.
    assert periodo_do_mes(2018, 11) == (utc(2018, 11, 1, 3), utc(2018, 12, 1, 2))


# --- Aba Resumo ----------------------------------------------------------


def test_resumo_soma_o_mes_e_bate_estoque_inicial_com_final(cliente_logado, novo_produto, gravar):
    cabo = novo_produto()
    gravar(cabo, utc(2026, 2, 10, 12), ENTRADA, 20)  # fevereiro: só conta no estoque inicial
    gravar(cabo, utc(2026, 3, 2, 12), ENTRADA, 10)
    gravar(cabo, utc(2026, 3, 5, 12), SAIDA, -3)
    gravar(cabo, utc(2026, 3, 6, 12), PERDA, -1, motivo=MotivoPerda.QUEBRA)
    gravar(cabo, utc(2026, 3, 7, 12), AJUSTE, -2, observacao="Contagem")
    gravar(cabo, utc(2026, 4, 2, 12), SAIDA, -5)  # abril: fora do relatório de março

    linha = resumo_por_codigo(baixar(cliente_logado))["CAB-001"]

    assert linha["Estoque inicial"] == 20
    assert linha["Entradas"] == 10
    assert linha["Saídas"] == 3
    assert linha["Perdas"] == 1
    assert linha["Ajustes"] == -2
    assert linha["Estoque final"] == 20 + 10 - 3 - 1 - 2 == 24
    assert linha["Valor das saídas"] == reais("59.7")  # 3 x R$ 19,90
    assert linha["Custo das perdas"] == reais("8.5")  # 1 x R$ 8,50


def test_resumo_usa_o_preco_da_epoca_e_nao_o_de_hoje(cliente_logado, sessao, novo_produto, gravar):
    cabo = novo_produto()
    gravar(cabo, utc(2026, 3, 1, 12), ENTRADA, 5)
    gravar(cabo, utc(2026, 3, 2, 12), SAIDA, -1, preco=1500)  # vendido a R$ 15,00 naquele dia
    cabo.preco_venda_centavos = 9990  # o preço mudou depois
    sessao.commit()

    linha = resumo_por_codigo(baixar(cliente_logado))["CAB-001"]

    assert linha["Valor das saídas"] == reais("15")


def test_borda_do_mes_segue_o_horario_de_brasilia(cliente_logado, novo_produto, gravar):
    cabo = novo_produto()
    gravar(cabo, utc(2026, 3, 1, 2, 59), ENTRADA, 1)  # 28/02 23:59 em Brasília: fevereiro
    gravar(cabo, utc(2026, 3, 1, 3, 0), ENTRADA, 10)  # 01/03 00:00 em Brasília: março
    gravar(cabo, utc(2026, 4, 1, 2, 59), ENTRADA, 100)  # 31/03 23:59 em Brasília: março
    gravar(cabo, utc(2026, 4, 1, 3, 0), ENTRADA, 1000)  # 01/04 00:00 em Brasília: abril

    linha = resumo_por_codigo(baixar(cliente_logado))["CAB-001"]

    assert linha["Estoque inicial"] == 1
    assert linha["Entradas"] == 110


def test_resumo_inclui_ativos_parados_e_desativados_que_se_mexeram(cliente_logado, novo_produto, gravar):
    novo_produto("PARADO", "Adaptador")  # ativo, sem movimento: aparece (com zeros)
    desativado_com_venda = novo_produto("VENDIDO", "Bateria", ativo=False)
    gravar(desativado_com_venda, utc(2026, 3, 1, 12), ENTRADA, 1)
    novo_produto("ESQUECIDO", "Capa", ativo=False)  # desativado e parado: fica de fora

    assert list(resumo_por_codigo(baixar(cliente_logado))) == ["PARADO", "VENDIDO"]


def test_resumo_tem_linha_de_total(cliente_logado, novo_produto, gravar):
    cabo, capa = novo_produto("CAB-001", "Cabo"), novo_produto("CAP-001", "Capa")
    gravar(cabo, utc(2026, 3, 1, 12), ENTRADA, 4)
    gravar(capa, utc(2026, 3, 1, 12), ENTRADA, 6)
    gravar(capa, utc(2026, 3, 2, 12), SAIDA, -2)

    total = linhas(baixar(cliente_logado)["Resumo"])[-1]

    assert total[0] == "Total"
    assert total[4:6] == (10, 2)  # entradas, saídas
    assert total[9] == reais("39.8")  # 2 x R$ 19,90


def test_estoque_final_do_mes_atual_bate_com_o_estoque_do_produto(cliente_logado, sessao, maria, novo_produto):
    # Aqui usamos o serviço de verdade (data de agora), como na loja.
    cabo = novo_produto()
    registrar_movimentacao(sessao, maria, cabo.id, ENTRADA, 8)
    registrar_movimentacao(sessao, maria, cabo.id, SAIDA, 3)
    registrar_movimentacao(sessao, maria, cabo.id, PERDA, 1, motivo_perda=MotivoPerda.DEFEITO)
    agora = datetime.now(FUSO_DA_LOJA)

    linha = resumo_por_codigo(baixar(cliente_logado, agora.year, agora.month))["CAB-001"]

    sessao.refresh(cabo)
    assert linha["Estoque final"] == cabo.estoque_atual == 4


# --- Aba Movimentações ---------------------------------------------------


def test_aba_movimentacoes_lista_o_mes_em_ordem_com_hora_de_brasilia(cliente_logado, novo_produto, gravar):
    cabo = novo_produto()
    entrada = gravar(cabo, utc(2026, 3, 2, 15, 30), ENTRADA, 5)
    perda = gravar(cabo, utc(2026, 3, 3, 1, 0), PERDA, -1, motivo=MotivoPerda.FURTO, observacao="Vitrine aberta")

    aba = baixar(cliente_logado)["Movimentações"]
    cabecalho, *dados = linhas(aba)

    assert cabecalho[:7] == ("Data e hora", "Produto", "Código", "Tipo", "Quantidade", "Motivo da perda", "Observação")
    assert dados == [
        (datetime(2026, 3, 2, 12, 30), "Cabo USB-C", "CAB-001", "Entrada", 5, None, None,
         0, reais("8.5"), reais("19.9"), "Maria Silva", entrada.id, None),
        # 03/03 01:00 UTC = 02/03 22:00 em Brasília
        (datetime(2026, 3, 2, 22, 0), "Cabo USB-C", "CAB-001", "Perda", -1, "Furto", "Vitrine aberta",
         0, reais("8.5"), reais("19.9"), "Maria Silva", perda.id, None),
    ]
    assert aba["A2"].number_format == "dd/mm/yyyy hh:mm"
    assert aba["I2"].number_format == '"R$" #,##0.00'


def test_texto_que_parece_formula_fica_como_texto(cliente_logado, novo_produto, gravar):
    # Segurança: sem o cuidado do relatório, o Excel executaria isto como fórmula.
    cabo = novo_produto(nome='=HYPERLINK("http://golpe.exemplo","Clique")')
    gravar(cabo, utc(2026, 3, 2, 12), AJUSTE, 1, observacao="=1+1")

    planilha = baixar(cliente_logado)
    aba = planilha["Movimentações"]

    assert aba["G2"].value == "=1+1"
    assert aba["G2"].data_type == "s"  # "s" = texto; uma fórmula seria "f"
    assert aba["B2"].data_type == "s"
    assert planilha["Resumo"]["A5"].data_type == "s"


# --- Aba Perdas por motivo -----------------------------------------------


def test_perdas_por_motivo_lista_todos_os_motivos_com_total(cliente_logado, novo_produto, gravar):
    cabo = novo_produto()
    gravar(cabo, utc(2026, 3, 1, 12), ENTRADA, 10)
    gravar(cabo, utc(2026, 3, 2, 12), PERDA, -2, motivo=MotivoPerda.QUEBRA)
    gravar(cabo, utc(2026, 3, 3, 12), PERDA, -1, motivo=MotivoPerda.QUEBRA, custo=1000)
    gravar(cabo, utc(2026, 3, 4, 12), PERDA, -1, motivo=MotivoPerda.FURTO)
    gravar(cabo, utc(2026, 2, 4, 12), PERDA, -1, motivo=MotivoPerda.DEFEITO)  # fevereiro: não conta

    assert linhas(baixar(cliente_logado)["Perdas por motivo"]) == [
        ("Motivo", "Unidades perdidas", "Custo das perdas"),
        ("Defeito", 0, reais("0")),
        ("Quebra", 3, reais("27")),  # 2 x R$ 8,50 + 1 x R$ 10,00
        ("Furto", 1, reais("8.5")),
        ("Vencimento", 0, reais("0")),
        ("Outro", 0, reais("0")),
        ("Total", 4, reais("35.5")),
    ]


def test_mes_sem_nada_gera_relatorio_vazio_sem_erro(cliente_logado):
    planilha = baixar(cliente_logado, 2030, 1)

    assert linhas(planilha["Movimentações"]) == [linhas(planilha["Movimentações"])[0]]
    assert linhas(planilha["Perdas por motivo"])[-1] == ("Total", 0, reais("0"))


def test_caractere_invisivel_proibido_no_excel_nao_derruba_o_relatorio(cliente_logado, novo_produto, gravar):
    # "\x0b" (tabulação vertical) passa pela API, mas é proibido dentro do .xlsx.
    cabo = novo_produto(nome="Cabo\x0bUSB")
    gravar(cabo, utc(2026, 3, 2, 12), AJUSTE, 1, observacao="Linha 1\nLinha 2\tcom tab\x0b")

    aba = baixar(cliente_logado)["Movimentações"]

    assert aba["B2"].value == "Cabo\ufffdUSB"
    assert aba["G2"].value == "Linha 1\nLinha 2\tcom tab\ufffd"
