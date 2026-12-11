"""Tela do relatório do mês (relatorio.html), no navegador."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from openpyxl import load_workbook
from playwright.sync_api import Page, expect

from tests.navegador.apoio import abrir, entrar
from tests.navegador.dados import criar_produto, registrar

ERRO_500 = {"status": 500, "content_type": "application/json", "body": '{"detail":"Erro de teste no servidor."}'}


@pytest.fixture
def tela(pagina: Page, servidor) -> Page:
    produto = criar_produto(servidor, custo_centavos=5000)
    registrar(servidor, produto, "entrada", 10)
    registrar(servidor, produto, "perda", 1, motivo_perda="quebra")
    entrar(pagina)
    abrir(pagina, "/relatorio.html")
    return pagina


def mes_de_hoje() -> tuple[int, int]:
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo"))
    return hoje.year, hoje.month


def test_mes_atual_ja_vem_marcado(tela: Page):
    ano, mes = mes_de_hoje()

    expect(tela.locator("#mes")).to_have_value(str(mes))
    expect(tela.locator("#ano")).to_have_value(str(ano))


def test_baixa_a_planilha_do_mes_com_as_tres_abas(tela: Page, tmp_path):
    ano, mes = mes_de_hoje()
    with tela.expect_download() as download:
        tela.click("#botao-baixar")
    arquivo = download.value
    nome = f"relatorio-estoque-{ano}-{mes:02d}.xlsx"

    assert arquivo.suggested_filename == nome
    expect(tela.locator("#aviso-de-sucesso")).to_contain_text(f"iniciado ({nome})")
    expect(tela.locator("#botao-baixar")).to_have_text("Baixar relatório (.xlsx)")
    expect(tela.locator("#botao-baixar")).to_be_enabled()

    caminho = tmp_path / nome
    arquivo.save_as(caminho)
    planilha = load_workbook(caminho)
    assert planilha.sheetnames == ["Resumo", "Movimentações", "Perdas por motivo"]
    assert planilha["Movimentações"].max_row == 3  # cabeçalho + 2 movimentações
    perdas = {linha[0]: linha[1:] for linha in planilha["Perdas por motivo"].iter_rows(min_row=2, values_only=True)}
    assert perdas["Quebra"] == (1, 50)  # 1 unidade, R$ 50,00 de custo


def test_dois_envios_seguidos_baixam_uma_vez_so_e_a_mensagem_fala_do_mes_pedido(tela: Page):
    downloads = []
    tela.on("download", downloads.append)

    def devagar(rota):
        tela.wait_for_timeout(500)
        rota.continue_()

    tela.route("**/api/relatorios/mensal?*", devagar)
    tela.evaluate("() => { const f = document.querySelector('#formulario-relatorio'); f.requestSubmit(); f.requestSubmit(); }")
    expect(tela.locator("#botao-baixar")).to_have_text("Gerando relatório…")
    expect(tela.locator("#botao-baixar")).to_be_disabled()
    expect(tela.locator("#andamento")).to_have_text("Gerando relatório…")
    mes_pedido = tela.locator("#mes option:checked").inner_text()
    tela.select_option("#mes", "3" if mes_pedido != "Março" else "4")  # troca o mês durante a espera

    expect(tela.locator("#aviso-de-sucesso")).to_contain_text(f"Download do relatório de {mes_pedido}")
    expect(tela.locator("#andamento")).to_be_empty()
    tela.wait_for_timeout(500)
    assert len(downloads) == 1


@pytest.mark.parametrize("ano", ["1999", ""])
def test_ano_invalido_avisa_no_campo(tela: Page, ano):
    tela.fill("#ano", ano)
    tela.click("#botao-baixar")

    expect(tela.locator("#erro-ano")).to_have_text("Informe um ano entre 2000 e 2100.")
    expect(tela.locator("#ano")).to_have_attribute("aria-invalid", "true")
    expect(tela.locator("#ano")).to_be_focused()


def test_erro_do_servidor_aparece_em_portugues(tela: Page):
    tela.route("**/api/relatorios/mensal?*", lambda rota: rota.fulfill(**ERRO_500))
    tela.click("#botao-baixar")

    expect(tela.locator("#aviso-do-formulario")).to_have_text("Erro de teste no servidor.")


def test_erro_que_nao_e_json_tem_mensagem_generica(tela: Page):
    tela.route(
        "**/api/relatorios/mensal?*",
        lambda rota: rota.fulfill(status=502, content_type="text/html", body="<h1>Bad gateway</h1>"),
    )
    tela.click("#botao-baixar")

    expect(tela.locator("#aviso-do-formulario")).to_have_text("Algo deu errado (erro 502). Tente de novo em instantes.")


def test_falha_do_navegador_ao_preparar_o_arquivo_avisa(tela: Page):
    tela.evaluate("() => { URL.createObjectURL = () => { throw new Error('falha simulada'); }; }")
    tela.click("#botao-baixar")

    expect(tela.locator("#aviso-do-formulario")).to_have_text("Não foi possível preparar o download. Tente de novo.")
    expect(tela.locator("#botao-baixar")).to_be_enabled()


def test_mes_sem_movimentacoes_tambem_baixa(tela: Page):
    tela.select_option("#mes", "1")
    tela.fill("#ano", "2001")
    with tela.expect_download() as download:
        tela.click("#botao-baixar")

    assert download.value.suggested_filename == "relatorio-estoque-2001-01.xlsx"


def test_sessao_vencida_leva_ao_login_e_volta_ao_relatorio(tela: Page):
    tela.context.clear_cookies()
    tela.click("#botao-baixar")

    expect(tela).to_have_url(re.compile(r"/login\.html\?voltar=%2Frelatorio\.html$"))
