"""Tabelas do banco (models SQLAlchemy).

Todo model novo precisa ser importado aqui. Assim, quem importa `app.models`
(como o Alembic) enxerga todas as tabelas.
"""

from app.models.base import Base
from app.models.movimentacao import MotivoPerda, Movimentacao, MovimentacaoImutavel, TipoMovimentacao
from app.models.produto import Produto
from app.models.usuario import Usuario

__all__ = [
    "Base",
    "MotivoPerda",
    "Movimentacao",
    "MovimentacaoImutavel",
    "Produto",
    "TipoMovimentacao",
    "Usuario",
]
