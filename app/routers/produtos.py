"""Rotas de produtos (/api/produtos). Todas exigem login."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencias import usuario_atual
from app.schemas.produtos import ProdutoAtualizacao, ProdutoCriacao, ProdutoSaida
from app.schemas.tipos import ID_MAXIMO, Texto
from app.services import produtos as servico
from app.services.produtos import ProdutoNaoEncontrado, ProdutoRepetido

# dependencies=[...]: o login é exigido em todas as rotas deste arquivo.
# Id do produto na URL (/api/produtos/{produto_id}). O limite evita mandar ao
# banco um número maior do que a coluna aceita (o que daria erro 500).
IdProduto = Annotated[int, Path(ge=1, le=ID_MAXIMO)]

router = APIRouter(prefix="/api/produtos", tags=["produtos"], dependencies=[Depends(usuario_atual)])


def _erro_http(erro: Exception) -> HTTPException:
    """Converte os erros do serviço na resposta HTTP certa."""
    if isinstance(erro, ProdutoNaoEncontrado):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(erro))
    return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(erro))


@router.get("")
def listar(
    busca: Annotated[Texto | None, Query(max_length=120)] = None,
    categoria: Annotated[Texto | None, Query(max_length=60)] = None,
    ativo: bool | None = None,
    abaixo_do_minimo: bool | None = None,
    sessao: Session = Depends(get_db),
) -> list[ProdutoSaida]:
    """Lista os produtos. Filtros opcionais: busca (nome, código ou EAN),
    categoria, ativo e abaixo_do_minimo."""
    return servico.listar_produtos(sessao, busca, categoria, ativo, abaixo_do_minimo)


# Precisa vir antes de "/{produto_id}" para não ser confundida com um id.
@router.get("/categorias")
def listar_categorias(sessao: Session = Depends(get_db)) -> list[str]:
    """Categorias já usadas, para a tela sugerir ao cadastrar."""
    return servico.listar_categorias(sessao)


@router.post("", status_code=status.HTTP_201_CREATED)
def criar(dados: ProdutoCriacao, sessao: Session = Depends(get_db)) -> ProdutoSaida:
    try:
        return servico.criar_produto(sessao, dados)
    except ProdutoRepetido as erro:
        raise _erro_http(erro) from None


@router.get("/{produto_id}")
def obter(produto_id: IdProduto, sessao: Session = Depends(get_db)) -> ProdutoSaida:
    try:
        return servico.obter_produto(sessao, produto_id)
    except ProdutoNaoEncontrado as erro:
        raise _erro_http(erro) from None


@router.put("/{produto_id}")
def atualizar(produto_id: IdProduto, dados: ProdutoAtualizacao, sessao: Session = Depends(get_db)) -> ProdutoSaida:
    """Edita o produto. O estoque atual não pode ser editado aqui (só por movimentações)."""
    try:
        return servico.atualizar_produto(sessao, produto_id, dados)
    except (ProdutoNaoEncontrado, ProdutoRepetido) as erro:
        raise _erro_http(erro) from None
