"""Ponto de entrada da aplicação.

Aqui criamos o objeto FastAPI e registramos as rotas.
Para rodar:  uvicorn app.main:app --reload
"""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles

from app.cabecalhos import registrar_cabecalhos_de_seguranca
from app.config import obter_configuracoes
from app.database import SessionLocal
from app.demo import preencher_demonstracao
from app.erros import tratar_erro_de_validacao
from app.mesmo_site import registrar_protecao_contra_outros_sites
from app.routers import auth, demo, estoque, movimentacoes, produtos, relatorios, saude

# Lê as configurações já na inicialização: se o .env estiver errado
# (por exemplo, sem SECRET_KEY), o servidor nem sobe e mostra o motivo.
obter_configuracoes()


@asynccontextmanager
async def ao_iniciar(_app: FastAPI):
    """Roda uma vez quando o servidor sobe (antes do primeiro pedido)."""
    # Site de demonstração: o banco temporário nasce vazio a cada início e
    # recebe os dados de exemplo (veja app/demo.py).
    if obter_configuracoes().modo_demo:
        with SessionLocal() as sessao:
            preencher_demonstracao(sessao)
    yield


app = FastAPI(
    lifespan=ao_iniciar,
    title="Controle de Estoque",
    description="Controle de estoque para lojas de informática, celulares e assistência técnica.",
    version="0.1.0",
)

# Erros de validação (dados errados na requisição) com mensagens em português.
app.add_exception_handler(RequestValidationError, tratar_erro_de_validacao)

# Recusa pedidos que mudam dados vindos de outro site (veja app/mesmo_site.py).
# Registrada ANTES dos cabeçalhos: o último middleware registrado é o mais
# externo, então os cabeçalhos de segurança valem também para a recusa.
registrar_protecao_contra_outros_sites(app)

# Cabeçalhos de segurança em todas as respostas (veja app/cabecalhos.py).
registrar_cabecalhos_de_seguranca(app)

app.include_router(saude.router)
app.include_router(auth.router)
app.include_router(produtos.router)
app.include_router(movimentacoes.router)
app.include_router(estoque.router)
app.include_router(relatorios.router)
app.include_router(demo.router)


# Qualquer outro endereço começando com /api/ não existe. Sem esta rota, ele
# cairia nas páginas do frontend (abaixo) e a resposta não seria o JSON de
# erro de sempre (um POST, por exemplo, viraria "método não permitido").
@app.api_route("/api/{caminho:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"], include_in_schema=False)
def api_inexistente(caminho: str) -> None:
    raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Endereço da API não encontrado.")

# As páginas (HTML, CSS e JS) são servidas pelo próprio FastAPI, no mesmo
# endereço da API: um processo só, e o cookie de login funciona sem
# configuração extra. Precisa vir DEPOIS das rotas: o "/" pega tudo o que
# nenhuma rota acima pegou. html=True faz "/" abrir o index.html.
PASTA_FRONTEND = Path(__file__).resolve().parent.parent / "frontend"
app.mount("/", StaticFiles(directory=PASTA_FRONTEND, html=True), name="frontend")
