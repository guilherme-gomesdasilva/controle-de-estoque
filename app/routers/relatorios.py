"""Rotas de relatórios (/api/relatorios). Todas exigem login."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencias import usuario_atual
from app.services.relatorio_excel import gerar_relatorio_mensal

TIPO_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

router = APIRouter(prefix="/api/relatorios", tags=["relatórios"], dependencies=[Depends(usuario_atual)])


@router.get(
    "/mensal",
    response_class=Response,
    responses={200: {"content": {TIPO_XLSX: {}}, "description": "Arquivo .xlsx do mês."}},
)
def relatorio_mensal(
    ano: Annotated[int, Query(ge=2000, le=2100)],
    mes: Annotated[int, Query(ge=1, le=12)],
    sessao: Session = Depends(get_db),
) -> Response:
    """Baixa o relatório do mês em Excel (mês no horário de Brasília)."""
    conteudo = gerar_relatorio_mensal(sessao, ano, mes)
    nome_do_arquivo = f"relatorio-estoque-{ano}-{mes:02d}.xlsx"
    return Response(
        content=conteudo,
        media_type=TIPO_XLSX,
        # "attachment": o navegador baixa o arquivo em vez de tentar abri-lo.
        headers={"Content-Disposition": f'attachment; filename="{nome_do_arquivo}"'},
    )
