"""Detalhes de layout que os outros testes não cobrem, no navegador."""

import re

from playwright.sync_api import Page, expect
from sqlalchemy import update

from app.models import Usuario
from tests.navegador.apoio import USUARIA, abrir, entrar


def test_barra_lateral_fica_presa_e_cabe_mesmo_com_nome_longo(pagina: Page, servidor):
    with servidor.sessao() as sessao:
        sessao.execute(update(Usuario).where(Usuario.nome_usuario == USUARIA).values(nome="Maria " + "Silva " * 14))
        sessao.commit()
    pagina.set_viewport_size({"width": 1024, "height": 600})  # a menor largura com a barra lateral
    entrar(pagina)
    # Estoque: as tabelas não "empurram" a largura, então é onde o conteúdo
    # encolheria se não ocupasse a coluna inteira.
    abrir(pagina, "/estoque.html")

    # Em tela larga a lista fica sempre à mostra e não é popover; o botão some.
    expect(pagina.get_by_role("button", name="Menu")).to_be_hidden()
    expect(pagina.locator("#lista-menu")).not_to_have_attribute("popover", re.compile(".*"))
    expect(pagina.locator("#lista-menu").get_by_role("link", name="Produtos", exact=True)).to_be_visible()

    # O conteúdo ocupa toda a coluna ao lado da barra (e não encolhe).
    coluna = pagina.evaluate("innerWidth - document.querySelector('.topo').getBoundingClientRect().width")
    largura_do_conteudo = pagina.locator("main").evaluate("(e) => e.getBoundingClientRect().width")
    assert largura_do_conteudo == coluna

    # Página comprida: ao rolar, a barra continua no lugar.
    pagina.evaluate("document.querySelector('main').style.minHeight = '3000px'")
    pagina.evaluate("scrollTo(0, 1500)")
    assert pagina.evaluate("scrollY") == 1500
    barra = pagina.locator(".topo").evaluate("(e) => e.getBoundingClientRect().toJSON()")
    assert barra["top"] == 0 and barra["left"] == 0
    expect(pagina.get_by_role("button", name="Sair")).to_be_in_viewport()

    # O nome longo é cortado com "…" dentro da barra, sem alargar a página.
    nome = pagina.locator(".usuario [data-nome-do-usuario]").evaluate(
        "(e) => ({ direita: e.getBoundingClientRect().right, cortado: e.scrollWidth > e.clientWidth,"
        " linhas: Math.round(e.getBoundingClientRect().height / parseFloat(getComputedStyle(e).lineHeight)) })"
    )
    assert nome == {"direita": nome["direita"], "cortado": True, "linhas": 1}
    assert nome["direita"] <= barra["right"]
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 1024


def test_menu_do_celular_abre_pelo_botao(pagina: Page):
    pagina.set_viewport_size({"width": 390, "height": 800})
    entrar(pagina)
    abrir(pagina, "/estoque.html")
    produtos = pagina.locator("#lista-menu").get_by_role("link", name="Produtos", exact=True)
    botao = pagina.get_by_role("button", name="Menu")

    expect(produtos).to_be_hidden()  # a lista começa fechada
    botao.click()
    expect(produtos).to_be_visible()
    expect(pagina.locator("#lista-menu a[aria-current=page]")).to_have_text("Estoque")
    pagina.keyboard.press("Escape")  # fecha com Esc
    expect(produtos).to_be_hidden()

    botao.click()
    produtos.click()
    expect(pagina).to_have_url(re.compile(r"/produtos\.html$"))
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 390


def test_menu_se_ajusta_quando_a_largura_da_tela_muda(pagina: Page):
    entrar(pagina)  # tela larga
    lista = pagina.locator("#lista-menu")
    produtos = pagina.locator("#lista-menu").get_by_role("link", name="Produtos", exact=True)
    expect(produtos).to_be_visible()

    pagina.set_viewport_size({"width": 390, "height": 800})  # vira celular
    expect(lista).to_have_attribute("popover", "auto")
    expect(produtos).to_be_hidden()

    pagina.set_viewport_size({"width": 1100, "height": 800})  # volta a ser larga
    expect(lista).not_to_have_attribute("popover", re.compile(".*"))
    expect(produtos).to_be_visible()


def test_pagina_inicial_cabe_em_celular_estreito_com_letra_grande(pagina: Page, servidor):
    # Nome sem nenhum espaço: não cabe numa linha e precisa quebrar no meio
    # (no título "Olá, ...!" e no topo) em vez de alargar a página.
    with servidor.sessao() as sessao:
        sessao.execute(update(Usuario).where(Usuario.nome_usuario == USUARIA).values(nome="Ana" + "x" * 40))
        sessao.commit()
    entrar(pagina)
    pagina.set_viewport_size({"width": 320, "height": 700})
    pagina.evaluate("document.documentElement.style.fontSize = '20px'")  # como quem aumenta a letra

    expect(pagina.locator(".atalho").first).to_be_visible()
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 320


def test_foco_vai_para_o_botao_menu_quando_a_tela_estreita(pagina: Page):
    entrar(pagina)  # tela larga
    pagina.locator("#lista-menu").get_by_role("link", name="Produtos", exact=True).focus()

    pagina.set_viewport_size({"width": 390, "height": 800})  # a lista se fecha

    expect(pagina.get_by_role("button", name="Menu")).to_be_focused()
