"""cria tabela produtos

Revision ID: a2ab414bcbff
Revises: 766be2ea58ae
Create Date: 2026-12-11 22:58:15.610850

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Identificação desta migração e de qual ela vem depois.
revision: str = 'a2ab414bcbff'
down_revision: Union[str, Sequence[str], None] = '766be2ea58ae'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Cria a tabela de produtos."""
    op.create_table(
        'produtos',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('nome', sa.String(length=120), nullable=False),
        sa.Column('categoria', sa.String(length=60), nullable=False),
        sa.Column('codigo_interno', sa.String(length=30), nullable=False),
        sa.Column('ean', sa.String(length=14), nullable=True),
        sa.Column('custo_centavos', sa.Integer(), nullable=False),
        sa.Column('preco_venda_centavos', sa.Integer(), nullable=False),
        sa.Column('estoque_minimo', sa.Integer(), server_default='0', nullable=False),
        sa.Column('estoque_atual', sa.Integer(), server_default='0', nullable=False),
        # sa.true() em vez do sa.text('1') gerado (o PostgreSQL recusa '1').
        sa.Column('ativo', sa.Boolean(), server_default=sa.true(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
        sa.Column('atualizado_em', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint('custo_centavos >= 0', name=op.f('ck_produtos_custo_nao_negativo')),
        sa.CheckConstraint('preco_venda_centavos >= 0', name=op.f('ck_produtos_preco_nao_negativo')),
        sa.CheckConstraint('estoque_minimo >= 0', name=op.f('ck_produtos_estoque_minimo_nao_negativo')),
        sa.CheckConstraint('estoque_atual >= 0', name=op.f('ck_produtos_estoque_atual_nao_negativo')),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_produtos')),
        sa.UniqueConstraint('codigo_interno', name=op.f('uq_produtos_codigo_interno')),
        sa.UniqueConstraint('ean', name=op.f('uq_produtos_ean')),
    )


def downgrade() -> None:
    """Desfaz: apaga a tabela de produtos."""
    op.drop_table('produtos')
