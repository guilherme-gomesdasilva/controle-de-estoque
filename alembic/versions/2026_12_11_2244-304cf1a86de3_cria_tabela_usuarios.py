"""cria tabela usuarios

Revision ID: 304cf1a86de3
Revises:
Create Date: 2026-12-11 22:44:04.237384

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Identificação desta migração e de qual ela vem depois (None = é a primeira).
revision: str = '304cf1a86de3'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria a tabela de usuários."""
    op.create_table(
        'usuarios',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome_usuario', sa.String(length=50), nullable=False),
        sa.Column('nome', sa.String(length=100), nullable=False),
        sa.Column('senha_hash', sa.String(length=255), nullable=False),
        # sa.true() vira "1" no SQLite e "true" no PostgreSQL.
        # (O Alembic tinha gerado sa.text('1'), que o PostgreSQL recusa.)
        sa.Column('ativo', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_usuarios')),
        sa.UniqueConstraint('nome_usuario', name=op.f('uq_usuarios_nome_usuario')),
    )


def downgrade() -> None:
    """Desfaz: apaga a tabela de usuários."""
    op.drop_table('usuarios')
