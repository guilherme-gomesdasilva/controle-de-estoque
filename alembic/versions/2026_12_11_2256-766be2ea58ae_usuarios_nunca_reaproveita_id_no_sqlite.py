"""usuarios nunca reaproveita id no sqlite

Revision ID: 766be2ea58ae
Revises: 304cf1a86de3
Create Date: 2026-12-11 22:56:00

Por quê: no SQLite, sem AUTOINCREMENT, o id de um usuário apagado pode ser
dado ao próximo usuário criado. Um cookie de login antigo passaria a valer
para a pessoa nova. Com AUTOINCREMENT, os ids nunca se repetem.

O PostgreSQL já nunca repete ids, então lá esta migração não faz nada.
"""
from typing import Sequence, Union

from alembic import op


# Identificação desta migração e de qual ela vem depois.
revision: str = '766be2ea58ae'
down_revision: Union[str, Sequence[str], None] = '304cf1a86de3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _banco_e_sqlite() -> bool:
    return op.get_bind().dialect.name == 'sqlite'


def upgrade() -> None:
    """Recria a tabela usuarios (só no SQLite) com AUTOINCREMENT, mantendo os dados."""
    if not _banco_e_sqlite():
        return
    # recreate="always": o SQLite não sabe ligar o AUTOINCREMENT numa tabela
    # existente, então o Alembic cria uma tabela nova, copia os dados e troca.
    with op.batch_alter_table(
        'usuarios', recreate='always', table_kwargs={'sqlite_autoincrement': True}
    ):
        pass


def downgrade() -> None:
    """Desfaz: recria a tabela usuarios sem AUTOINCREMENT (só no SQLite)."""
    if not _banco_e_sqlite():
        return
    with op.batch_alter_table(
        'usuarios', recreate='always', table_kwargs={'sqlite_autoincrement': False}
    ):
        pass
