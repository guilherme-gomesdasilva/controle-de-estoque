"""Ponto de entrada da aplicação.

Aqui criamos o objeto FastAPI e registramos as rotas.
Para rodar:  uvicorn app.main:app --reload
"""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError

from app.config import obter_configuracoes
from app.erros import tratar_erro_de_validacao
from app.routers import auth, estoque, movimentacoes, produtos, relatorios, saude

# Lê as configurações já na inicialização: se o .env estiver errado
# (por exemplo, sem SECRET_KEY), o servidor nem sobe e mostra o motivo.
obter_configuracoes()

app = FastAPI(
    title="Controle de Estoque",
    description="Controle de estoque para lojas de informática, celulares e assistência técnica.",
    version="0.1.0",
)

# Erros de validação (dados errados na requisição) com mensagens em português.
app.add_exception_handler(RequestValidationError, tratar_erro_de_validacao)

app.include_router(saude.router)
app.include_router(auth.router)
app.include_router(produtos.router)
app.include_router(movimentacoes.router)
app.include_router(estoque.router)
app.include_router(relatorios.router)
