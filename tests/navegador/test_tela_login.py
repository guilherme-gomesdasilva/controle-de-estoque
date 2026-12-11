"""Login, proteção das páginas e Sair, no navegador."""

import re

import pytest
from playwright.sync_api import Page, expect

from tests.navegador.apoio import NOME_DA_USUARIA, SENHA, USUARIA, entrar


def test_sem_login_a_pagina_leva_ao_login_lembrando_de_onde_veio(pagina: Page):
    pagina.goto("/")

    expect(pagina).to_have_url(re.compile(r"/login\.html\?voltar=%2F$"))


def test_senha_errada_avisa_e_devolve_o_foco_para_a_senha(pagina: Page):
    pagina.goto("/login.html")
    pagina.fill("#nome_usuario", USUARIA)
    pagina.fill("#senha", "senha-errada")
    pagina.click("#botao-entrar")

    expect(pagina.locator("#aviso")).to_have_text("Usuário ou senha incorretos.")
    expect(pagina.locator("#botao-entrar")).to_be_enabled()
    expect(pagina.locator("#senha")).to_be_focused()


def test_mostrar_senha_troca_o_campo_para_texto_e_volta(pagina: Page):
    pagina.goto("/login.html")
    senha = pagina.locator("#senha")
    botao = pagina.locator("#mostrar-senha")

    botao.click()
    expect(senha).to_have_attribute("type", "text")
    expect(botao).to_have_attribute("aria-pressed", "true")
    botao.click()
    expect(senha).to_have_attribute("type", "password")


def test_usuario_vazio_nao_envia(pagina: Page):
    pedidos_de_login = []
    pagina.on("request", lambda pedido: pedidos_de_login.append(pedido) if "/api/auth/login" in pedido.url else None)
    pagina.goto("/login.html")
    pagina.fill("#senha", SENHA)
    pagina.click("#botao-entrar")

    expect(pagina.locator("#nome_usuario")).to_be_focused()  # o navegador aponta o campo vazio
    pagina.wait_for_timeout(300)
    assert pedidos_de_login == []  # nada foi enviado ao servidor
    expect(pagina).to_have_url(re.compile(r"/login\.html"))


def test_login_certo_mostra_o_nome_como_texto(pagina: Page):
    entrar(pagina)

    expect(pagina.locator("h1")).to_have_text(f"Olá, {NOME_DA_USUARIA}!")
    # O "<b>" do nome apareceu escrito, e não virou negrito (HTML).
    expect(pagina.locator("main b")).to_have_count(0)


def test_quem_ja_esta_logado_e_levado_do_login_para_a_inicial(pagina: Page):
    entrar(pagina)
    pagina.goto("/login.html")

    expect(pagina).to_have_url(re.compile(r"/$"))


@pytest.mark.parametrize(
    "destino",
    [
        "https://site-falso.example/",
        "//site-falso.example/",
        "/\\site-falso.example/",
        "javascript:alert(1)",
        "/%E0%A4%A",
        "/LOGIN.html",
    ],
)
def test_voltar_para_fora_do_site_e_ignorado(pagina: Page, servidor, destino):
    entrar(pagina)
    pagina.goto(f"/login.html?{_parametro('voltar', destino)}")

    pagina.wait_for_url(lambda url: "login.html" not in url)
    assert pagina.url.startswith(servidor.url + "/")


def test_voltar_para_uma_pagina_do_proprio_site_e_respeitado(pagina: Page):
    entrar(pagina)
    pagina.goto(f"/login.html?{_parametro('voltar', '/?aba=x')}")

    expect(pagina).to_have_url(re.compile(r"/\?aba=x$"))


def test_falha_ao_sair_avisa_e_continua_na_pagina(pagina: Page):
    entrar(pagina)
    pagina.route("**/api/auth/logout", lambda rota: rota.fulfill(status=500, body="erro"))
    pagina.click("#botao-sair")

    expect(pagina.locator("#aviso-da-pagina")).not_to_be_empty()
    expect(pagina).to_have_url(re.compile(r"/$"))
    expect(pagina.locator("#botao-sair")).to_be_enabled()


def test_sair_volta_ao_login_e_as_paginas_pedem_login_de_novo(pagina: Page):
    entrar(pagina)
    pagina.click("#botao-sair")
    expect(pagina).to_have_url(re.compile(r"/login\.html\?voltar="))

    pagina.goto("/produtos.html")
    expect(pagina).to_have_url(re.compile(r"/login\.html\?voltar=%2Fprodutos\.html$"))


def test_erro_no_servidor_mostra_aviso_em_vez_de_pagina_em_branco(pagina: Page):
    pagina.route("**/api/auth/eu", lambda rota: rota.fulfill(status=500, body="erro"))
    pagina.goto("/")

    expect(pagina.locator("#aviso-da-pagina")).to_contain_text("erro 500")


def _parametro(nome: str, valor: str) -> str:
    from urllib.parse import urlencode

    return urlencode({nome: valor})
