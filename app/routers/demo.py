"""Rotas do site de demonstração (veja app/demo.py).

- GET /api/demo: diz se este site é a demonstração. A tela de login usa
  para decidir se mostra o botão "Entrar como visitante". Não exige login.
- POST /api/demo/entrar: entra na conta de visitante, sem senha. Só existe
  com MODO_DEMO=true; no site de verdade responde 404, como qualquer
  endereço que não existe.
"""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.config import obter_configuracoes
from app.database import get_db
from app.demo import obter_visitante
from app.routers.auth import gravar_cookie_de_sessao
from app.schemas.auth import UsuarioSaida

router = APIRouter(prefix="/api/demo", tags=["demonstração"])


@router.get("")
def situacao_da_demonstracao() -> dict[str, bool]:
    return {"ativa": obter_configuracoes().modo_demo}


@router.post("/entrar")
def entrar_como_visitante(response: Response, sessao: Session = Depends(get_db)) -> UsuarioSaida:
    if not obter_configuracoes().modo_demo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Endereço da API não encontrado.")

    visitante = obter_visitante(sessao)
    if visitante is None:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="A demonstração ainda está sendo preparada. Tente de novo em instantes.",
        )
    gravar_cookie_de_sessao(response, visitante)
    return UsuarioSaida.model_validate(visitante)
