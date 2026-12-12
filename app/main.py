"""Ponto de entrada da aplicação.

Aqui criamos o objeto FastAPI e registramos as rotas.
Para rodar:  uvicorn app.main:app --reload
"""

from fastapi import FastAPI

from app.config import obter_configuracoes
from app.routers import saude

# Lê as configurações já na inicialização: se o .env estiver errado
# (por exemplo, sem SECRET_KEY), o servidor nem sobe e mostra o motivo.
obter_configuracoes()

app = FastAPI(
    title="Controle de Estoque",
    description="Controle de estoque para lojas de informática, celulares e assistência técnica.",
    version="0.1.0",
)

app.include_router(saude.router)
