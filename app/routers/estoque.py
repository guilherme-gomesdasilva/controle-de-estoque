"""Rotas de estoque (/api/estoque). Todas exigem login."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencias import usuario_atual
from app.schemas.estoque import ItemEstoque
from app.schemas.tipos import texto_com_limite
from app.services import estoque as servico

router = APIRouter(prefix="/api/estoque", tags=["estoque"], dependencies=[Depends(usuario_atual)])


@router.get("")
def estoque_atual(
    busca: texto_com_limite(120) | None = None,
    categoria: texto_com_limite(60) | None = None,
    sessao: Session = Depends(get_db),
) -> list[ItemEstoque]:
    """Estoque atual de cada produto ativo. Filtros opcionais: busca (nome,
    código ou EAN) e categoria."""
    return servico.listar_estoque(sessao, busca, categoria)


@router.get("/alertas")
def alertas(sessao: Session = Depends(get_db)) -> list[ItemEstoque]:
    """Só os produtos ativos abaixo do estoque mínimo, os mais urgentes primeiro."""
    return servico.listar_alertas(sessao)
