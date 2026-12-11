"""Site de demonstração no navegador: entrada de visitante e faixa de aviso."""

import re

import pytest
from playwright.sync_api import Page, expect

from tests.navegador.apoio import abrir, entrar

FAIXA = "Demonstração com dados de exemplo"


def test_site_de_verdade_nao_mostra_nada_da_demonstracao(pagina: Page):
    with pagina.expect_response("**/api/demo"):
        pagina.goto("/login.html")
    # Dá tempo de o JavaScript tratar a resposta antes de conferir.
    pagina.evaluate("new Promise((pronto) => setTimeout(pronto, 300))")
    expect(pagina.get_by_role("button", name="Entrar como visitante")).to_be_hidden()

    entrar(pagina)
    abrir(pagina, "/estoque.html")
    expect(pagina.get_by_text(FAIXA)).to_have_count(0)


@pytest.mark.demonstracao
def test_visitante_entra_sem_senha_e_ve_os_dados_de_exemplo(pagina: Page):
    pagina.goto("/login.html")
    pagina.get_by_role("button", name="Entrar como visitante").click()

    expect(pagina).to_have_url(re.compile(r"/$"))
    expect(pagina.get_by_role("heading", level=1)).to_have_text("Olá, Visitante!")
    expect(pagina.get_by_text(FAIXA)).to_be_visible()

    abrir(pagina, "/estoque.html")
    expect(pagina.get_by_text(FAIXA)).to_be_visible()  # em todas as páginas internas
    expect(pagina.get_by_role("heading", name="Repor estoque (4)")).to_be_visible()


@pytest.mark.demonstracao
def test_visitante_vai_para_a_pagina_que_tentou_abrir(pagina: Page):
    pagina.goto("/historico.html")  # sem login: vai para o login, lembrando o destino
    expect(pagina).to_have_url(re.compile(r"/login\.html\?voltar="))

    pagina.get_by_role("button", name="Entrar como visitante").click()

    expect(pagina).to_have_url(re.compile(r"/historico\.html$"))


@pytest.mark.demonstracao
@pytest.mark.aceita_erro_http(503)
def test_erro_ao_entrar_como_visitante_aparece_e_deixa_tentar_de_novo(pagina: Page):
    tentativas = []

    def responder_que_ainda_prepara(rota):
        tentativas.append(rota.request)
        rota.fulfill(
            status=503,
            content_type="application/json",
            body='{"detail": "A demonstração ainda está sendo preparada. Tente de novo em instantes."}',
        )

    pagina.route("**/api/demo/entrar", responder_que_ainda_prepara)
    pagina.goto("/login.html")
    botao = pagina.get_by_role("button", name="Entrar como visitante")

    botao.click()

    expect(pagina.locator("#aviso-demonstracao")).to_have_text(
        "A demonstração ainda está sendo preparada. Tente de novo em instantes."
    )
    expect(botao).to_be_enabled()
    expect(botao).to_be_focused()  # o teclado continua de onde estava
    expect(pagina).to_have_url(re.compile(r"/login\.html$"))

    botao.click()  # tenta de novo: manda outro pedido
    expect(pagina.locator("#aviso-demonstracao")).to_contain_text("sendo preparada")
    assert len(tentativas) == 2


@pytest.mark.demonstracao
def test_nao_entra_de_dois_jeitos_ao_mesmo_tempo(pagina: Page):
    pagina.goto("/login.html")
    pagina.fill("#nome_usuario", "alguem")
    pagina.fill("#senha", "qualquer-senha")
    visitante = pagina.get_by_role("button", name="Entrar como visitante")
    expect(visitante).to_be_visible()
    # Segura o login com senha "no meio do caminho" até o fim do teste.
    pagina.route("**/api/auth/login", lambda rota: None)

    pagina.get_by_role("button", name="Entrar", exact=True).click()

    expect(visitante).to_be_disabled()  # enquanto um login anda, o outro espera


@pytest.mark.demonstracao
def test_pagina_nao_fica_presa_esperando_a_resposta_da_demonstracao(pagina: Page):
    pagina.goto("/login.html")
    pagina.get_by_role("button", name="Entrar como visitante").click()
    expect(pagina).to_have_url(re.compile(r"/$"))
    # Daqui em diante, a resposta de /api/demo demora 4 s.
    def atrasar(rota):
        pagina.wait_for_timeout(4000)
        rota.continue_()

    pagina.route("**/api/demo", atrasar)

    pagina.goto("/estoque.html")

    # A página aparece antes da resposta; a faixa entra quando ela chega.
    expect(pagina.locator("main")).to_be_visible(timeout=3000)
    expect(pagina.locator(".faixa-demonstracao")).to_have_count(0)
    expect(pagina.locator(".faixa-demonstracao")).to_be_visible(timeout=8000)
