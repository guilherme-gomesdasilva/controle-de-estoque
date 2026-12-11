"""Tela de histórico (historico.html), no navegador."""

import re
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest
from playwright.sync_api import Page, expect

from tests.navegador.apoio import abrir, entrar
from tests.navegador.dados import criar_produto, desativar, registrar

# 1 entrada do produto desativado + 62 do fone (60 entradas, 1 saída, 1 perda).
TOTAL = 63


@pytest.fixture
def produtos(servidor) -> dict[str, int]:
    ids = {
        "fone": criar_produto(servidor, nome="Fone Bluetooth", categoria="Áudio", codigo_interno="FON-001"),
        "antigo": criar_produto(servidor, nome="Antigo", codigo_interno="ANT-001"),
    }
    registrar(servidor, ids["antigo"], "entrada", 2)
    desativar(servidor, ids["antigo"])
    for _ in range(60):
        registrar(servidor, ids["fone"], "entrada", 1)
    registrar(servidor, ids["fone"], "saida", 2)
    registrar(servidor, ids["fone"], "perda", 1, motivo_perda="quebra")
    return ids


def abrir_historico(pagina: Page, endereco: str = "/historico.html") -> None:
    entrar(pagina)
    abrir(pagina, endereco)
    expect(pagina.locator("#resumo")).not_to_be_empty()


def resumo(pagina: Page):
    return pagina.locator("#resumo")


def test_historico_de_um_produto_pelo_endereco_com_paginas(pagina: Page, produtos):
    abrir_historico(pagina, f"/historico.html?produto_id={produtos['fone']}")

    expect(resumo(pagina)).to_have_text("62 movimentações encontradas.")
    expect(pagina.locator("#produto_id option:checked")).to_contain_text("Fone")
    expect(pagina.locator("#numero-da-pagina")).to_have_text("Página 1 de 2")
    expect(pagina.locator("#pagina-anterior")).to_be_disabled()
    expect(pagina.locator("#linhas tr")).to_have_count(50)
    expect(pagina.locator("#linhas tr").first).to_contain_text("Perda")  # a mais nova primeiro


def test_proxima_pagina_foca_a_tabela_e_fica_no_endereco(pagina: Page, produtos):
    abrir_historico(pagina, f"/historico.html?produto_id={produtos['fone']}")
    pagina.click("#pagina-seguinte")

    expect(pagina.locator("#numero-da-pagina")).to_have_text("Página 2 de 2")
    expect(pagina.locator("#linhas tr")).to_have_count(12)
    expect(pagina.locator("#pagina-seguinte")).to_be_disabled()
    expect(pagina.locator("#caixa-tabela")).to_be_focused()
    expect(pagina).to_have_url(re.compile(r"\?produto_id=\d+&pagina=2$"))

    pagina.reload()
    expect(pagina.locator("#numero-da-pagina")).to_have_text("Página 2 de 2")


def test_filtro_de_tipo_mostra_o_motivo_e_esconde_a_paginacao(pagina: Page, produtos):
    abrir_historico(pagina)
    pagina.select_option("#tipo", "perda")
    pagina.click("#filtros button[type=submit]")

    expect(resumo(pagina)).to_have_text("1 movimentação encontrada.")
    expect(pagina.locator(".paginacao")).to_be_hidden()
    expect(pagina.locator("#linhas tr")).to_contain_text("Quebra")


def test_limpar_filtros_volta_a_tudo_e_limpa_o_endereco(pagina: Page, produtos):
    abrir_historico(pagina, "/historico.html?tipo=perda")
    pagina.click("#botao-limpar")

    expect(resumo(pagina)).to_have_text(f"{TOTAL} movimentações encontradas.")
    expect(pagina).to_have_url(re.compile(r"/historico\.html$"))
    expect(pagina.locator("#produto_id")).to_contain_text("Antigo (ANT-001) · desativado")


def test_periodo_de_hoje_e_periodo_sem_movimentacoes(pagina: Page, produtos):
    hoje = datetime.now(ZoneInfo("America/Sao_Paulo")).date().isoformat()
    abrir_historico(pagina)
    pagina.fill("#data_inicio", hoje)
    pagina.fill("#data_fim", hoje)
    pagina.click("#filtros button[type=submit]")
    expect(pagina).to_have_url(re.compile(rf"data_inicio={hoje}"))
    expect(resumo(pagina)).to_have_text(f"{TOTAL} movimentações encontradas.")

    pagina.fill("#data_inicio", "2099-01-01")
    pagina.fill("#data_fim", "2099-01-02")
    pagina.click("#filtros button[type=submit]")
    expect(resumo(pagina)).to_have_text("Nenhuma movimentação encontrada com esses filtros.")
    expect(pagina.locator("#caixa-tabela")).to_be_hidden()


def test_datas_invertidas_avisam(pagina: Page, produtos):
    abrir_historico(pagina)
    pagina.fill("#data_inicio", "2026-05-10")
    pagina.fill("#data_fim", "2026-05-01")
    pagina.click("#filtros button[type=submit]")

    expect(pagina.locator("#aviso-dos-filtros")).to_have_text("A data final não pode ser anterior à data inicial.")


def test_endereco_com_valores_invalidos_volta_para_o_padrao(pagina: Page, produtos):
    abrir_historico(pagina, "/historico.html?pagina=99&tipo=xyz&produto_id=abc")

    expect(pagina.locator("#numero-da-pagina")).to_have_text("Página 2 de 2")  # a última que existe
    expect(pagina.locator("#tipo option:checked")).to_have_text("Todos")
    expect(pagina.locator("#produto_id option:checked")).to_have_text("Todos")


def test_pagina_mal_escrita_no_endereco_vira_a_primeira(pagina: Page, produtos):
    abrir_historico(pagina, "/historico.html?pagina=1e3")

    expect(pagina.locator("#numero-da-pagina")).to_have_text("Página 1 de 2")


def test_produto_que_nao_esta_na_lista_continua_no_filtro(pagina: Page, produtos):
    abrir_historico(pagina, "/historico.html?produto_id=999")

    expect(pagina.locator("#produto_id option:checked")).to_have_text("Produto nº 999")
    expect(resumo(pagina)).to_have_text("Nenhuma movimentação encontrada com esses filtros.")
    expect(pagina).to_have_url(re.compile(r"\?produto_id=999$"))


def test_proxima_continua_a_lista_da_tela_e_nao_o_filtro_nao_aplicado(pagina: Page, produtos):
    abrir_historico(pagina)
    pagina.select_option("#tipo", "perda")  # mexeu, mas não clicou em Filtrar
    pagina.click("#pagina-seguinte")

    expect(pagina.locator("#numero-da-pagina")).to_have_text("Página 2 de 2")
    expect(pagina.locator("#linhas tr")).to_have_count(TOTAL - 50)
    expect(pagina).to_have_url(re.compile(r"/historico\.html\?pagina=2$"))


def test_resposta_atrasada_nao_aparece_depois_de_datas_invalidas(pagina: Page, produtos):
    abrir_historico(pagina)

    def devagar(rota):
        pagina.wait_for_timeout(800)
        rota.continue_()

    pagina.route("**/api/movimentacoes?*", devagar)
    # Espera a resposta lenta chegar de verdade antes de conferir a tela.
    with pagina.expect_request_finished(lambda pedido: "/api/movimentacoes?" in pedido.url):
        pagina.click("#filtros button[type=submit]")  # pedido lento a caminho
        pagina.fill("#data_inicio", "2026-05-10")
        pagina.fill("#data_fim", "2026-05-01")
        pagina.click("#filtros button[type=submit]")  # datas invertidas
    pagina.wait_for_timeout(300)  # tempo para a tela (não) usar a resposta antiga

    expect(pagina.locator("#aviso-dos-filtros")).to_contain_text("anterior")
    expect(pagina.locator("#caixa-tabela")).to_be_hidden()
    expect(resumo(pagina)).to_be_empty()


def test_erro_da_api_esconde_a_lista_antiga(pagina: Page, produtos):
    abrir_historico(pagina)
    pagina.route(
        "**/api/movimentacoes?*",
        lambda rota: rota.fulfill(status=500, content_type="application/json", body='{"detail":"Erro de teste."}'),
    )
    pagina.select_option("#tipo", "saida")
    pagina.click("#filtros button[type=submit]")

    expect(pagina.locator("#aviso-dos-filtros")).to_have_text("Erro de teste.")
    expect(pagina.locator("#caixa-tabela")).to_be_hidden()
    expect(pagina.locator(".paginacao")).to_be_hidden()

    pagina.unroute("**/api/movimentacoes?*")
    pagina.click("#filtros button[type=submit]")
    expect(resumo(pagina)).to_have_text("1 movimentação encontrada.")
    expect(pagina.locator("#aviso-dos-filtros")).to_be_empty()


def test_lista_de_produtos_falhou_mas_o_filtro_do_endereco_vale(pagina: Page, produtos):
    pagina.route(
        "**/api/produtos",
        lambda rota: rota.fulfill(status=500, content_type="application/json", body='{"detail":"Erro de teste."}'),
    )
    abrir_historico(pagina, f"/historico.html?produto_id={produtos['fone']}")

    expect(resumo(pagina)).to_have_text("62 movimentações encontradas.")
    expect(pagina.locator("#produto_id option:checked")).to_have_text(f"Produto nº {produtos['fone']}")


def test_no_celular_nao_ha_rolagem_lateral(pagina: Page, produtos):
    pagina.set_viewport_size({"width": 390, "height": 800})
    abrir_historico(pagina)

    assert pagina.evaluate("document.documentElement.scrollWidth") <= 390
