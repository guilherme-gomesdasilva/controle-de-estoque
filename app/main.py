"""Ponto de entrada da aplicação.

Aqui criamos o objeto FastAPI e registramos as rotas.
Para rodar:  uvicorn app.main:app --reload
"""

from fastapi import FastAPI

from app.routers import saude

app = FastAPI(
    title="Controle de Estoque",
    description="Controle de estoque para lojas de informática, celulares e assistência técnica.",
    version="0.1.0",
)

app.include_router(saude.router)
