"""Recusa pedidos que mudam dados quando eles vêm de outro site.

O problema: o login fica num cookie, e o navegador manda esse cookie sozinho.
Um site malicioso aberto em outra aba poderia tentar fazer o navegador de
quem está logado enviar um pedido para cá (sair, entrar com outra conta,
registrar uma movimentação...). Isso se chama CSRF.

O cookie com SameSite=Strict já barra a maior parte disso. Esta é uma segunda
camada, que vale para todo POST, PUT, PATCH e DELETE (de qualquer endereço,
para que uma rota nova já nasça protegida):

1. Sec-Fetch-Site: o próprio navegador diz de onde o pedido saiu, e nenhum
   site consegue mudar esse cabeçalho. Só aceitamos "same-origin" (deste
   site) e "none" (a pessoa digitou o endereço ou usou um favorito).
2. Navegadores antigos não mandam esse cabeçalho, mas mandam o Origin
   (o endereço do site que fez o pedido): ele precisa ser este site.
3. Sem nenhum dos dois, o pedido não veio de um navegador (curl, testes,
   scripts): é aceito, porque esse ataque só existe dentro de um navegador.
"""

from urllib.parse import urlsplit

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

METODOS_QUE_MUDAM_DADOS = {"POST", "PUT", "PATCH", "DELETE"}
ORIGENS_ACEITAS = {"same-origin", "none"}
MENSAGEM = "Pedido recusado: ele veio de outro site. Use o sistema pelo próprio endereço dele."


def veio_de_outro_site(request: Request) -> bool:
    origem_segundo_o_navegador = request.headers.get("sec-fetch-site")
    if origem_segundo_o_navegador is not None:
        return origem_segundo_o_navegador not in ORIGENS_ACEITAS

    origem = request.headers.get("origin")
    if origem is None:
        return False
    # Compara só "endereço:porta" (netloc): atrás de um proxy com HTTPS, o
    # "https" do Origin pode chegar aqui como "http", e isso não é outro site.
    # Um Origin "null" (página local, sandbox...) não tem endereço e é recusado.
    return urlsplit(origem).netloc.lower() != request.url.netloc.lower()


def registrar_protecao_contra_outros_sites(app: FastAPI) -> None:
    @app.middleware("http")
    async def recusar_pedidos_de_outros_sites(request: Request, chamar_proximo):
        if request.method in METODOS_QUE_MUDAM_DADOS and veio_de_outro_site(request):
            return JSONResponse({"detail": MENSAGEM}, status_code=status.HTTP_403_FORBIDDEN)
        return await chamar_proximo(request)
