"""Testes de que o FastAPI serve as páginas do frontend (pasta frontend/).

O comportamento das telas (JavaScript) é conferido no navegador; aqui
garantimos que os arquivos chegam e que a API continua respondendo.
"""

import re

import pytest

from app.main import PASTA_FRONTEND


@pytest.mark.parametrize(
    "caminho, tipo",
    [
        ("/", "text/html"),
        ("/login.html", "text/html"),
        ("/css/estilo.css", "text/css"),
        ("/js/api.js", "javascript"),
        ("/js/login.js", "javascript"),
        ("/js/pagina.js", "javascript"),
        ("/js/inicio.js", "javascript"),
        ("/produtos.html", "text/html"),
        ("/js/produtos.js", "javascript"),
        ("/js/dinheiro.js", "javascript"),
        ("/js/formulario.js", "javascript"),
        ("/movimentacoes.html", "text/html"),
        ("/js/movimentacoes.js", "javascript"),
        ("/js/textos.js", "javascript"),
        ("/js/elementos.js", "javascript"),
        ("/js/linha-movimentacao.js", "javascript"),
        ("/estoque.html", "text/html"),
        ("/js/estoque.js", "javascript"),
        ("/historico.html", "text/html"),
        ("/js/historico.js", "javascript"),
        ("/relatorio.html", "text/html"),
        ("/js/relatorio.js", "javascript"),
    ],
)
def test_arquivos_do_frontend_sao_servidos(cliente, caminho, tipo):
    resposta = cliente.get(caminho)

    assert resposta.status_code == 200
    assert tipo in resposta.headers["content-type"]


def test_api_continua_respondendo_com_o_frontend_montado(cliente):
    # O frontend fica em "/", mas as rotas da API vêm antes e têm prioridade.
    assert cliente.get("/saude").json() == {"ok": True}
    assert cliente.get("/api/auth/eu").status_code == 401
    assert cliente.get("/docs").status_code == 200
    assert cliente.get("/openapi.json").status_code == 200


@pytest.mark.parametrize("metodo", ["get", "post", "put", "delete"])
def test_endereco_de_api_inexistente_responde_404_em_json(cliente, metodo):
    resposta = getattr(cliente, metodo)("/api/nao-existe")

    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Endereço da API não encontrado."}


def test_cabecalhos_de_seguranca_nas_paginas_e_na_api(cliente):
    pagina = cliente.get("/login.html")
    api = cliente.get("/api/auth/eu")

    for resposta in (pagina, api):
        assert resposta.headers["x-content-type-options"] == "nosniff"
        assert "default-src 'self'" in resposta.headers["content-security-policy"]
        assert "frame-ancestors 'none'" in resposta.headers["content-security-policy"]
    assert api.headers["cache-control"] == "no-store"
    assert "cache-control" not in pagina.headers or "no-store" not in pagina.headers["cache-control"]


def test_documentacao_fica_sem_csp_para_continuar_funcionando(cliente):
    resposta = cliente.get("/docs")

    assert "content-security-policy" not in resposta.headers
    assert resposta.headers["x-content-type-options"] == "nosniff"


def test_https_pede_ao_navegador_usar_sempre_https(cliente):
    # O cliente dos testes acessa por https://, como o site publicado.
    for caminho in ("/login.html", "/api/auth/eu"):
        assert cliente.get(caminho).headers["strict-transport-security"] == "max-age=31536000"


def test_http_nao_manda_o_pedido_de_https(cliente):
    # Desenvolvimento em http://127.0.0.1: o cabeçalho não teria efeito.
    resposta = cliente.get("http://testserver/login.html")

    assert "strict-transport-security" not in resposta.headers


def test_arquivo_inexistente_responde_404(cliente):
    assert cliente.get("/nao-existe.html").status_code == 404


def test_pasta_fora_do_frontend_nao_e_servida(cliente):
    # Proteção do StaticFiles: "../" não sai da pasta frontend/ (não expõe o .env, o código...).
    resposta = cliente.get("/..%2F.env.example")

    assert resposta.status_code == 404


def test_pagina_inicial_comeca_escondida_ate_confirmar_o_login(cliente):
    html = cliente.get("/").text

    assert re.search(r"<main[^>]*\bhidden\b", html)
    assert re.search(r'<div class="usuario"[^>]*\bhidden\b', html)  # nome e botão Sair também
    assert 'src="/js/inicio.js"' in html


def test_formulario_de_login_ajuda_o_gerenciador_de_senhas(cliente):
    html = cliente.get("/login.html").text

    assert 'autocomplete="username"' in html
    assert 'autocomplete="current-password"' in html
    assert 'method="post"' in html  # sem JavaScript, a senha não vai para a URL


def test_paginas_nao_tem_javascript_embutido():
    # Todo JavaScript fica em arquivos .js: nada de <script> com código dentro
    # nem onclick="...". Isso facilita revisar e permite, no futuro, uma
    # política de segurança (CSP) que bloqueia scripts embutidos.
    for pagina in PASTA_FRONTEND.glob("*.html"):
        html = pagina.read_text(encoding="utf-8")
        assert not re.search(r"<script(?![^>]*\bsrc=)[^>]*>", html), pagina.name
        assert not re.search(r"\son[a-z]+=", html), pagina.name


PAGINAS_INTERNAS = (
    "/",
    "/produtos.html",
    "/movimentacoes.html",
    "/estoque.html",
    "/historico.html",
    "/relatorio.html",
)


def test_paginas_internas_tem_menu_com_a_pagina_atual_marcada(cliente):
    for caminho in PAGINAS_INTERNAS:
        html = cliente.get(caminho).text
        links_atuais = [link for link in re.findall(r"<a\b[^>]*>", html) if 'aria-current="page"' in link]
        assert len(links_atuais) == 1, caminho
        assert f'href="{caminho}"' in links_atuais[0], caminho


def test_menu_e_igual_em_todas_as_paginas_internas(cliente):
    # Quem cria uma página nova precisa lembrar de pôr o link em todas as outras.
    for caminho in PAGINAS_INTERNAS:
        html = cliente.get(caminho).text
        menu = re.search(r'<nav class="menu".*?</nav>', html, re.DOTALL).group()
        assert re.findall(r'href="([^"]+)"', menu) == list(PAGINAS_INTERNAS), caminho
