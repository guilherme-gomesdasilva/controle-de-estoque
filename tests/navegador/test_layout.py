"""Detalhes de layout que os outros testes não cobrem, no navegador."""

from playwright.sync_api import Page, expect
from sqlalchemy import update

from app.models import Usuario
from tests.navegador.apoio import USUARIA, abrir, entrar


def test_topo_preso_fica_em_uma_linha_mesmo_com_nome_longo(pagina: Page, servidor):
    with servidor.sessao() as sessao:
        sessao.execute(update(Usuario).where(Usuario.nome_usuario == USUARIA).values(nome="Maria " + "Silva " * 14))
        sessao.commit()
    pagina.set_viewport_size({"width": 1024, "height": 800})  # a menor largura com o topo preso
    entrar(pagina)
    abrir(pagina, "/historico.html")

    topo = pagina.locator(".topo")
    expect(topo).to_have_css("position", "sticky")
    altura_do_topo = topo.evaluate("(e) => e.getBoundingClientRect().height")
    espaco_reservado = pagina.evaluate("parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop)")
    assert altura_do_topo <= espaco_reservado  # o que rola até o topo nunca fica atrás dele
    assert pagina.evaluate("document.documentElement.scrollWidth") <= 1024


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
