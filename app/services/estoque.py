"""Consultas de estoque: quanto há de cada produto e quais precisam de reposição.

O estoque em si (produtos.estoque_atual) só muda por movimentações
(services/movimentacoes.py). Aqui só lemos.
"""

from sqlalchemy import case, select
from sqlalchemy.orm import Session

from app.models import Produto
from app.services.produtos import listar_produtos


def listar_estoque(sessao: Session, busca: str | None = None, categoria: str | None = None) -> list[Produto]:
    """Estoque atual dos produtos ATIVOS, em ordem de nome.

    Produtos desativados ficam de fora: não são mais vendidos nem repostos.
    """
    return listar_produtos(sessao, busca=busca, categoria=categoria, ativo=True)


def listar_alertas(sessao: Session) -> list[Produto]:
    """Produtos ativos com estoque ABAIXO do mínimo, os mais urgentes primeiro.

    Ordem:
    1. sem nenhuma unidade (zerados), porque já não dá para vender;
    2. depois, quem está mais longe do mínimo (faltam mais unidades);
    3. em empate, por nome.
    """
    falta = Produto.estoque_minimo - Produto.estoque_atual
    zerado_primeiro = case((Produto.estoque_atual == 0, 0), else_=1)
    consulta = (
        select(Produto)
        .where(Produto.ativo.is_(True), Produto.estoque_atual < Produto.estoque_minimo)
        .order_by(zerado_primeiro, falta.desc(), Produto.nome, Produto.id)
    )
    return list(sessao.scalars(consulta))
