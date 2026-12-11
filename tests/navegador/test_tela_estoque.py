"""Tela de estoque (estoque.html), no navegador."""

import re

import pytest
from playwright.sync_api import Page, expect

from tests.navegador.apoio import abrir, entrar
from tests.navegador.dados import criar_produto, desativar, registrar


@pytest.fixture
def produtos(servidor) -> dict[str, int]:
    """Cabo com 3 (mínimo 5), carregador zerado (mínimo 2), fone com 57 (ok) e um desativado."""
    ids = {
        "cabo": criar_produto(servidor),
        "carregador": criar_produto(
            servidor, nome="Carregador USB 20W", categoria="Carregadores", codigo_interno="CAR-020", estoque_minimo=2
        ),
        "fone": criar_produto(
            servidor, nome="Fone Bluetooth", categoria="Áudio", codigo_interno="FON-001", estoque_minimo=1
        ),
        "antigo": criar_produto(servidor, nome="Antigo", codigo_interno="ANT-001"),
    }
    registrar(servidor, ids["cabo"], "entrada", 3)
    registrar(servidor, ids["fone"], "entrada", 57)
    desativar(servidor, ids["antigo"])
    return ids


@pytest.fixture
def tela(pagina: Page, produtos) -> Page:
    entrar(pagina)
    abrir(pagina, "/estoque.html")
    expect(pagina.locator("#todos tr")).to_have_count(3)
    return pagina


def test_repor_estoque_mostra_os_zerados_primeiro_e_quanto_comprar(tela: Page):
    expect(tela.locator("#titulo-alertas")).to_have_text("Repor estoque (2)")
    alertas = tela.locator("#alertas tr")
    expect(alertas).to_have_count(2)
    expect(alertas.first).to_contain_text("Carregador USB 20W")
    expect(alertas.first).to_contain_text("2 unidade(s)")
    expect(alertas.nth(1)).to_contain_text("Cabo USB-C 1m")


def test_todos_os_produtos_ativos_com_a_situacao_em_texto(tela: Page):
    todos = tela.locator("#todos")
    expect(todos).not_to_contain_text("Antigo")
    expect(todos.locator("tr", has_text="Carregador")).to_contain_text("Zerado")
    expect(todos.locator("tr", has_text="Cabo")).to_contain_text("Abaixo do mínimo")
    expect(todos.locator("tr", has_text="Fone")).to_contain_text("Ok")


def test_links_de_acao_dizem_o_nome_do_produto_ao_leitor_de_tela(tela: Page):
    expect(tela.get_by_role("link", name="Registrar entrada Carregador USB 20W")).to_have_count(1)
    expect(tela.get_by_role("link", name="Histórico Fone Bluetooth")).to_have_count(1)


def test_busca_e_categoria_filtram_e_sem_resultado_esconde_a_tabela(tela: Page):
    tela.fill("#busca", "fone")
    tela.press("#busca", "Enter")
    expect(tela.locator("#todos tr")).to_have_count(1)

    tela.fill("#busca", "")
    tela.select_option("#filtro-categoria", "Cabos")
    tela.click("#filtros button[type=submit]")
    expect(tela.locator("#todos tr")).to_have_count(1)
    expect(tela.locator("#todos tr")).to_contain_text("Cabo")

    tela.fill("#busca", "zzz")
    tela.click("#filtros button[type=submit]")
    expect(tela.locator("#lista-vazia")).to_be_visible()
    expect(tela.locator("#caixa-todos")).to_be_hidden()


def test_celula_dos_botoes_continua_sendo_celula_de_tabela(tela: Page):
    display = tela.locator("#alertas td").last.evaluate("(td) => getComputedStyle(td).display")
    assert display == "table-cell"


def test_registrar_entrada_pelo_alerta_e_voltar_tira_o_alerta(tela: Page, produtos):
    tela.get_by_role("link", name="Registrar entrada Carregador USB 20W").click()
    expect(tela).to_have_url(re.compile(rf"/movimentacoes\.html\?produto_id={produtos['carregador']}&tipo=entrada$"))
    expect(tela.locator("#produto_id")).to_have_value(str(produtos["carregador"]))
    expect(tela.locator("input[name=tipo][value=entrada]")).to_be_checked()

    tela.fill("#quantidade", "5")
    tela.click("#botao-registrar")
    expect(tela.locator("#aviso-de-sucesso")).not_to_be_empty()
    tela.go_back()

    expect(tela.locator("#titulo-alertas")).to_have_text("Repor estoque (1)")
    expect(tela.locator("#alertas")).not_to_contain_text("Carregador")


def test_erro_da_lista_some_quando_a_busca_seguinte_da_certo(tela: Page):
    tela.route(
        "**/api/estoque?*",
        lambda rota: rota.fulfill(status=500, content_type="application/json", body='{"detail":"Erro de teste."}'),
    )
    tela.click("#filtros button[type=submit]")
    expect(tela.locator("#aviso-da-lista")).to_have_text("Erro de teste.")

    tela.unroute("**/api/estoque?*")
    tela.click("#filtros button[type=submit]")
    expect(tela.locator("#aviso-da-lista")).to_be_empty()


def test_sem_produtos_abaixo_do_minimo_avisa(pagina: Page, servidor):
    produto = criar_produto(servidor, estoque_minimo=1)
    registrar(servidor, produto, "entrada", 5)
    entrar(pagina)
    abrir(pagina, "/estoque.html")

    expect(pagina.locator("#sem-alertas")).to_be_visible()
    expect(pagina.locator("#caixa-alertas")).to_be_hidden()


def test_no_celular_nao_ha_rolagem_lateral(tela: Page):
    tela.set_viewport_size({"width": 390, "height": 800})
    tela.reload()
    expect(tela.locator("#todos tr")).to_have_count(3)

    assert tela.evaluate("document.documentElement.scrollWidth") <= 390
