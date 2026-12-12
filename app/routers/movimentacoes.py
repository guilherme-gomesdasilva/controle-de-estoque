"""Rotas de movimentações (/api/movimentacoes). Todas exigem login."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencias import usuario_atual
from app.models import TipoMovimentacao, Usuario
from app.schemas.movimentacoes import MovimentacaoEntrada, MovimentacaoSaida, PaginaDeMovimentacoes
from app.schemas.tipos import ID_MAXIMO, Data
from app.services import movimentacoes as servico
from app.services.movimentacoes import (
    EstoqueInsuficiente,
    FiltroInvalido,
    MovimentacaoInvalida,
    ProdutoDesativado,
)
from app.services.produtos import ProdutoNaoEncontrado

PAGINA_MAXIMA = 100_000

router = APIRouter(prefix="/api/movimentacoes", tags=["movimentações"], dependencies=[Depends(usuario_atual)])


@router.post("", status_code=status.HTTP_201_CREATED)
def registrar(
    dados: MovimentacaoEntrada,
    usuario: Usuario = Depends(usuario_atual),
    sessao: Session = Depends(get_db),
) -> MovimentacaoSaida:
    """Registra entrada, saída, perda ou ajuste. Quem fez é o usuário logado."""
    try:
        return servico.registrar_movimentacao(sessao, usuario, **dados.model_dump())
    except ProdutoNaoEncontrado as erro:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail=str(erro)) from None
    except (EstoqueInsuficiente, ProdutoDesativado) as erro:
        # 409 (conflito): os dados estão certos, mas a situação atual do
        # produto não permite (sem estoque, desativado).
        raise HTTPException(status.HTTP_409_CONFLICT, detail=str(erro)) from None
    except MovimentacaoInvalida as erro:
        # 422: os dados não seguem as regras (ex.: perda sem motivo).
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(erro)) from None


@router.get("")
def historico(
    data_inicio: Data | None = None,
    data_fim: Data | None = None,
    produto_id: Annotated[int | None, Query(ge=1, le=ID_MAXIMO)] = None,
    tipo: TipoMovimentacao | None = None,
    # Limite de páginas: evita números gigantes, que o banco não aceita.
    pagina: Annotated[int, Query(ge=1, le=PAGINA_MAXIMA)] = 1,
    por_pagina: Annotated[int, Query(ge=1, le=200)] = 50,
    sessao: Session = Depends(get_db),
) -> PaginaDeMovimentacoes:
    """Histórico com filtros opcionais. Datas no formato AAAA-MM-DD (horário de Brasília)."""
    try:
        itens, total = servico.listar_movimentacoes(
            sessao, data_inicio, data_fim, produto_id, tipo, pagina, por_pagina
        )
    except FiltroInvalido as erro:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(erro)) from None
    return PaginaDeMovimentacoes(itens=itens, total=total, pagina=pagina, por_pagina=por_pagina)
