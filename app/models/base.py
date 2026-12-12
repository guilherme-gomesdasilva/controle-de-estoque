"""Classe mãe de todas as tabelas.

Fica num arquivo separado do database.py de propósito: assim o Alembic
consegue ler a estrutura das tabelas sem abrir conexão nenhuma com o banco.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Regra de nomes para índices e restrições (chave única, chave estrangeira...).
# Sem isto, cada banco inventa um nome diferente, e as migrações ficam
# difíceis de manter, principalmente no SQLite.
# Exemplo: a chave única de usuarios.nome_usuario se chama "uq_usuarios_nome_usuario".
CONVENCAO_DE_NOMES = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Classe mãe das tabelas. Os models herdam dela."""

    metadata = MetaData(naming_convention=CONVENCAO_DE_NOMES)
