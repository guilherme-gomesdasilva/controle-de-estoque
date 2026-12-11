"""Tela de produtos (produtos.html) e a conversão de dinheiro (js/dinheiro.js), no navegador."""

import pytest
from playwright.sync_api import Page, expect

from tests.navegador.apoio import abrir, entrar
from tests.navegador.dados import criar_produto, desativar

NOME_COM_HTML = "Cabo USB-C <img src=x onerror=alert(1)>"


@pytest.fixture
def tela(pagina: Page) -> Page:
    entrar(pagina)
    abrir(pagina, "/produtos.html")
    return pagina


def converter(pagina: Page, funcao: str, valores: list):
    """Chama uma função de js/dinheiro.js no navegador e devolve os resultados."""
    return pagina.evaluate(
        "async ([funcao, valores]) => { const d = await import('/js/dinheiro.js'); return valores.map((v) => d[funcao](v)); }",
        [funcao, valores],
    )


def test_reais_digitados_viram_centavos(pagina: Page):
    pagina.goto("/login.html")
    exemplos = {
        "12,50": 1250, "12,5": 1250, "12": 1200, "0,01": 1, "0,1": 10,
        "1.234,56": 123456, "R$ 19,90": 1990, " 7,00 ": 700, "100000,99": 10000099,
        " R$ 1,00": 100, "R$ 1,00": 100,
    }

    assert converter(pagina, "reaisParaCentavos", list(exemplos)) == list(exemplos.values())


def test_valores_mal_escritos_viram_null(pagina: Page):
    pagina.goto("/login.html")
    invalidos = ["12.50", "12,505", "abc", "", "-5", "1.23,45", "1,2,3", "9999999999999"]

    assert converter(pagina, "reaisParaCentavos", invalidos) == [None] * len(invalidos)


def test_centavos_viram_texto_em_reais(pagina: Page):
    pagina.goto("/login.html")

    assert converter(pagina, "centavosParaTexto", [0, 5, 1250, 100000099]) == ["0,00", "0,05", "12,50", "1000000,99"]
    assert converter(pagina, "formatarReais", [0, 5, 1990, 123456789]) == [
        "R$ 0,00", "R$ 0,05", "R$ 19,90", "R$ 1.234.567,89",
    ]


def test_menu_marca_a_pagina_atual(tela: Page):
    expect(tela.locator("nav a[aria-current=page]")).to_have_attribute("href", "/produtos.html")


def test_cadastro_incompleto_marca_os_campos_e_foca_o_primeiro(tela: Page):
    tela.click("#botao-novo")
    expect(tela.locator("#nome")).to_be_focused()
    tela.fill("#custo", "12.50")  # ponto em vez de vírgula
    tela.click("#botao-salvar")

    for campo in ["nome", "categoria", "codigo_interno", "custo_centavos", "preco_venda_centavos"]:
        expect(tela.locator(f"#erro-{campo}")).not_to_be_empty()
    expect(tela.locator("#nome")).to_be_focused()
    expect(tela.locator("#nome")).to_have_attribute("aria-invalid", "true")

    tela.fill("#nome", "x")
    expect(tela.locator("#erro-nome")).to_be_empty()


def preencher_produto(tela: Page, ean: str = "") -> None:
    tela.fill("#nome", NOME_COM_HTML)
    tela.fill("#categoria", "Cabos")
    tela.fill("#codigo_interno", "cab-001")
    tela.fill("#ean", ean)
    tela.fill("#custo", "8,5")
    tela.fill("#preco_venda", "19,90")
    tela.fill("#estoque_minimo", "5")


def test_ean_com_digito_errado_mostra_o_erro_da_api_no_campo(tela: Page):
    tela.click("#botao-novo")
    preencher_produto(tela, ean="7891234567890")
    tela.click("#botao-salvar")

    expect(tela.locator("#erro-ean")).to_contain_text("último dígito")


def test_enter_num_campo_salva_e_o_nome_aparece_como_texto(tela: Page):
    tela.click("#botao-novo")
    preencher_produto(tela, ean="7891234567895")
    tela.locator("#estoque_minimo").press("Enter")  # Enter salva (não cancela)

    expect(tela.locator("dialog")).to_be_hidden()
    linha = tela.locator("#linhas tr")
    expect(linha).to_have_count(1)
    expect(linha).to_contain_text("CAB-001")  # o código é guardado em maiúsculas
    expect(linha).to_contain_text("R$ 19,90")
    expect(linha).to_contain_text("abaixo do mínimo (5)")
    expect(linha).to_contain_text(NOME_COM_HTML)
    expect(tela.locator("#linhas img")).to_have_count(0)  # o <img> não virou imagem
    expect(tela.locator("#aviso-de-sucesso")).to_contain_text("cadastrado")


def test_etiqueta_abaixo_do_minimo_tem_espaco_depois_do_numero(tela: Page, servidor):
    criar_produto(servidor)  # estoque 0, mínimo 5
    tela.reload()
    etiqueta = tela.locator("#linhas .etiqueta-alerta")

    expect(etiqueta).to_have_text("abaixo do mínimo (5)")
    assert etiqueta.evaluate("(e) => getComputedStyle(e).marginInlineStart") != "0px"

    tela.set_viewport_size({"width": 390, "height": 800})  # no celular (cartões) também
    expect(tela.locator("thead")).to_be_hidden()
    assert etiqueta.evaluate("(e) => getComputedStyle(e).marginInlineStart") != "0px"


def test_codigo_repetido_avisa_e_cancelar_fecha_sem_salvar(tela: Page, servidor):
    criar_produto(servidor)
    tela.reload()
    tela.click("#botao-novo")
    tela.fill("#nome", "Outro cabo")
    tela.fill("#categoria", "Cabos")
    tela.fill("#codigo_interno", "CAB-001")
    tela.fill("#custo", "1")
    tela.fill("#preco_venda", "2")
    tela.click("#botao-salvar")
    expect(tela.locator("#aviso-do-formulario")).to_contain_text("CAB-001")

    tela.click("dialog >> text=Cancelar")
    expect(tela.locator("dialog")).to_be_hidden()
    expect(tela.locator("#linhas tr")).to_have_count(1)


def test_edicao_mostra_os_valores_em_reais_e_o_estoque(tela: Page, servidor):
    criar_produto(servidor)
    tela.reload()
    tela.click("#linhas button")

    expect(tela.locator("#preco_venda")).to_have_value("19,90")
    expect(tela.locator("#custo")).to_have_value("8,50")
    expect(tela.locator("#estoque-atual")).to_have_text("0")


def test_esc_nao_fecha_enquanto_salva_e_o_foco_volta_ao_editar(tela: Page, servidor):
    produto_id = criar_produto(servidor)
    tela.reload()

    def salvar_devagar(rota):
        if rota.request.method == "PUT":
            tela.wait_for_timeout(800)  # servidor lento só no salvar
        rota.continue_()

    tela.route("**/api/produtos/*", salvar_devagar)
    tela.click("#linhas button")
    tela.click("#botao-salvar")
    tela.keyboard.press("Escape")
    expect(tela.locator("dialog")).to_have_attribute("open", "")
    expect(tela.locator("#botao-cancelar")).to_be_disabled()

    expect(tela.locator("dialog")).to_be_hidden()
    expect(tela.locator(f"button[data-id-produto='{produto_id}']")).to_be_focused()


def test_desativar_tira_da_lista_e_o_preco_e_salvo_em_centavos(tela: Page, servidor):
    criar_produto(servidor)
    tela.reload()
    tela.click("#linhas button")
    tela.fill("#preco_venda", "1.299,99")
    tela.uncheck("#ativo")
    tela.click("#botao-salvar")

    expect(tela.locator("dialog")).to_be_hidden()
    expect(tela.locator("#lista-vazia")).to_be_visible()
    expect(tela.locator("#botao-novo")).to_be_focused()  # o produto saiu da lista

    tela.check("#mostrar-desativados")
    tela.click("#filtros button[type=submit]")
    expect(tela.locator("#linhas tr")).to_contain_text("Desativado")
    expect(tela.locator("#linhas tr")).to_contain_text("R$ 1.299,99")
    precos = tela.evaluate("async () => (await (await fetch('/api/produtos')).json()).map((p) => p.preco_venda_centavos)")
    assert precos == [129999]


def test_filtros_sem_resultado_avisam(tela: Page, servidor):
    criar_produto(servidor)
    tela.reload()
    tela.select_option("#filtro-categoria", "Cabos")
    tela.fill("#busca", "nada-com-isso")
    tela.click("#filtros button[type=submit]")

    expect(tela.locator("#lista-vazia")).to_be_visible()


def test_resposta_antiga_e_lenta_nao_substitui_a_lista_nova(tela: Page, servidor):
    criar_produto(servidor)
    criar_produto(servidor, nome="Carregador USB 20W", categoria="Carregadores", codigo_interno="CAR-020")
    tela.reload()
    expect(tela.locator("#linhas tr")).to_have_count(2)

    def busca_sem_resultado_lenta(rota):
        if "nada-com-isso" in rota.request.url:
            tela.wait_for_timeout(800)
        rota.continue_()

    tela.route("**/api/produtos?*", busca_sem_resultado_lenta)
    # Espera a resposta lenta chegar de verdade antes de conferir a tela.
    with tela.expect_request_finished(lambda pedido: "nada-com-isso" in pedido.url):
        tela.fill("#busca", "nada-com-isso")
        tela.click("#filtros button[type=submit]")  # lenta: não acharia nada
        tela.fill("#busca", "Carregador")
        tela.click("#filtros button[type=submit]")  # rápida: acha só o carregador
        expect(tela.locator("#linhas tr")).to_have_count(1)
    tela.wait_for_timeout(300)  # tempo para a tela (não) usar a resposta antiga

    # Continua a lista da 2ª busca (1 produto), e não a da 1ª (nenhum) nem a inicial (2).
    expect(tela.locator("#linhas tr")).to_have_count(1)
    expect(tela.locator("#linhas tr")).to_contain_text("Carregador")
    expect(tela.locator("#lista-vazia")).to_be_hidden()


def test_no_celular_a_tabela_vira_cartoes_com_rotulos(tela: Page, servidor):
    criar_produto(servidor)
    tela.set_viewport_size({"width": 390, "height": 800})
    tela.reload()

    expect(tela.locator("thead")).to_be_hidden()
    expect(tela.locator("#linhas tr")).to_contain_text("Preço: R$ 19,90")
    expect(tela.locator("#linhas tr")).to_contain_text("Categoria: Cabos")
    assert tela.evaluate("document.documentElement.scrollWidth") <= 390

    tela.click("#linhas button")
    tela.keyboard.press("Escape")
    expect(tela.locator("dialog")).to_be_hidden()


def test_produto_desativado_nao_aparece_por_padrao(tela: Page, servidor):
    desativar(servidor, criar_produto(servidor))
    tela.reload()

    expect(tela.locator("#lista-vazia")).to_be_visible()
