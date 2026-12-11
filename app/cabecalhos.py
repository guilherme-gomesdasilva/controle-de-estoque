"""Cabeçalhos de segurança HTTP, colocados em todas as respostas.

São instruções para o navegador, uma "segunda camada" de proteção:

- X-Content-Type-Options: nosniff
    O navegador respeita o tipo de arquivo informado (não "adivinha" que um
    texto é um script, por exemplo).
- Content-Security-Policy (CSP)
    Lista de onde a página pode carregar coisas. Aqui: só deste próprio site
    ('self'). Se algum dia um texto malicioso conseguisse entrar no HTML como
    <script>, o navegador se recusaria a rodá-lo. "frame-ancestors 'none'"
    impede que outro site mostre nossas páginas dentro de um quadro (iframe)
    para enganar quem clica ("clickjacking").
- Strict-Transport-Security (HSTS), só em respostas por HTTPS
    Depois do primeiro acesso, o navegador passa a usar sempre HTTPS neste
    endereço por um ano, mesmo que alguém digite "http://" ou clique num link
    antigo: ninguém no meio do caminho consegue rebaixar a conexão. Em HTTP
    (o desenvolvimento em http://127.0.0.1) ele não é enviado: lá não teria
    efeito, e o navegador o ignora em conexões sem HTTPS de qualquer forma.
    No Render, o sistema sabe que o acesso foi por HTTPS pelos cabeçalhos do
    proxy (veja o --proxy-headers no Dockerfile).
- Cache-Control: no-store (só na API)
    Respostas da API (nome do usuário, estoque...) não ficam guardadas no
    cache do navegador, onde outra pessoa no mesmo computador poderia vê-las.

A documentação automática (/docs e /redoc) carrega arquivos de outro site
(CDN) e tem script embutido, então fica sem a CSP.
"""

from fastapi import FastAPI, Request

POLITICA_DE_CONTEUDO = "default-src 'self'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'"
CAMINHOS_DA_DOCUMENTACAO = ("/docs", "/redoc")
UM_ANO_EM_SEGUNDOS = 365 * 24 * 60 * 60
POLITICA_DE_HTTPS = f"max-age={UM_ANO_EM_SEGUNDOS}"


def registrar_cabecalhos_de_seguranca(app: FastAPI) -> None:
    @app.middleware("http")
    async def cabecalhos_de_seguranca(request: Request, chamar_proximo):
        resposta = await chamar_proximo(request)
        caminho = request.url.path

        resposta.headers["X-Content-Type-Options"] = "nosniff"
        if request.url.scheme == "https":
            resposta.headers["Strict-Transport-Security"] = POLITICA_DE_HTTPS
        if not caminho.startswith(CAMINHOS_DA_DOCUMENTACAO):
            resposta.headers["Content-Security-Policy"] = POLITICA_DE_CONTEUDO
        if caminho.startswith("/api/"):
            resposta.headers["Cache-Control"] = "no-store"
        return resposta
