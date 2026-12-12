"""cria tabela movimentacoes

Revision ID: 4023e9d608b1
Revises: a2ab414bcbff
Create Date: 2026-12-11 23:11:33.969873

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# Identificação desta migração e de qual ela vem depois.
revision: str = '4023e9d608b1'
down_revision: Union[str, Sequence[str], None] = 'a2ab414bcbff'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Triggers: o próprio banco recusa qualquer UPDATE ou DELETE em movimentações
# (elas nunca mudam; erros se corrigem com um ajuste). O SQL é diferente em cada
# banco. Cópia do que está em app/models/movimentacao.py: uma migração guarda
# o SQL da época dela, mesmo que o código da aplicação mude depois.
MENSAGEM_ALTERACAO = "Movimentações não podem ser alteradas. Para corrigir, registre um ajuste."
MENSAGEM_EXCLUSAO = "Movimentações não podem ser apagadas. Para corrigir, registre um ajuste."

TRIGGERS_SQLITE = [
    f"""CREATE TRIGGER movimentacoes_impedir_alteracao BEFORE UPDATE ON movimentacoes
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_ALTERACAO}'); END""",
    f"""CREATE TRIGGER movimentacoes_impedir_exclusao BEFORE DELETE ON movimentacoes
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_EXCLUSAO}'); END""",
]

TRIGGERS_POSTGRESQL = [
    f"""CREATE FUNCTION movimentacoes_impedir_mudanca() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        RAISE EXCEPTION '{MENSAGEM_ALTERACAO}';
    END IF;
    RAISE EXCEPTION '{MENSAGEM_EXCLUSAO}';
END;
$$""",
    """CREATE TRIGGER movimentacoes_impedir_mudanca BEFORE UPDATE OR DELETE ON movimentacoes
FOR EACH ROW EXECUTE FUNCTION movimentacoes_impedir_mudanca()""",
]


def _nome_do_banco() -> str:
    return op.get_context().dialect.name  # "sqlite" ou "postgresql"


def upgrade() -> None:
    """Cria a tabela de movimentações, com as regras (CHECK) e os índices do histórico."""
    op.create_table(
        'movimentacoes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('produto_id', sa.Integer(), nullable=False),
        sa.Column('tipo', sa.Enum('entrada', 'saida', 'perda', 'ajuste', name='tipo_valido', native_enum=False, create_constraint=True, length=20), nullable=False),
        sa.Column('quantidade', sa.Integer(), nullable=False),
        sa.Column('motivo_perda', sa.Enum('defeito', 'quebra', 'furto', 'vencimento', 'outro', name='motivo_perda_valido', native_enum=False, create_constraint=True, length=20), nullable=True),
        sa.Column('observacao', sa.String(length=500), nullable=True),
        sa.Column('movimentacao_corrigida_id', sa.Integer(), nullable=True),
        sa.Column('custo_unitario_centavos', sa.Integer(), nullable=False),
        sa.Column('preco_unitario_centavos', sa.Integer(), nullable=False),
        sa.Column('estoque_apos', sa.Integer(), nullable=False),
        sa.Column('usuario_id', sa.Integer(), nullable=False),
        sa.Column('criado_em', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("(tipo = 'entrada' AND quantidade > 0) OR (tipo IN ('saida', 'perda') AND quantidade < 0) OR (tipo = 'ajuste' AND quantidade <> 0)", name=op.f('ck_movimentacoes_sinal_da_quantidade')),
        sa.CheckConstraint("(tipo = 'perda' AND motivo_perda IS NOT NULL) OR (tipo <> 'perda' AND motivo_perda IS NULL)", name=op.f('ck_movimentacoes_motivo_so_em_perda')),
        sa.CheckConstraint("movimentacao_corrigida_id IS NULL OR tipo = 'ajuste'", name=op.f('ck_movimentacoes_correcao_so_em_ajuste')),
        sa.CheckConstraint("observacao IS NOT NULL OR (tipo <> 'ajuste' AND (motivo_perda IS NULL OR motivo_perda <> 'outro'))", name=op.f('ck_movimentacoes_observacao_obrigatoria')),
        sa.CheckConstraint('custo_unitario_centavos >= 0', name=op.f('ck_movimentacoes_custo_nao_negativo')),
        sa.CheckConstraint('estoque_apos >= 0', name=op.f('ck_movimentacoes_estoque_apos_nao_negativo')),
        sa.CheckConstraint('observacao IS NULL OR length(trim(observacao)) > 0', name=op.f('ck_movimentacoes_observacao_nao_vazia')),
        sa.CheckConstraint('preco_unitario_centavos >= 0', name=op.f('ck_movimentacoes_preco_nao_negativo')),
        sa.ForeignKeyConstraint(['movimentacao_corrigida_id'], ['movimentacoes.id'], name=op.f('fk_movimentacoes_movimentacao_corrigida_id_movimentacoes'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['produto_id'], ['produtos.id'], name=op.f('fk_movimentacoes_produto_id_produtos'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['usuario_id'], ['usuarios.id'], name=op.f('fk_movimentacoes_usuario_id_usuarios'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_movimentacoes')),
    )
    with op.batch_alter_table('movimentacoes', schema=None) as batch_op:
        batch_op.create_index('ix_movimentacoes_criado_em', ['criado_em'], unique=False)
        batch_op.create_index('ix_movimentacoes_produto_id_criado_em', ['produto_id', 'criado_em'], unique=False)
        batch_op.create_index('ix_movimentacoes_tipo', ['tipo'], unique=False)

    triggers = TRIGGERS_SQLITE if _nome_do_banco() == 'sqlite' else TRIGGERS_POSTGRESQL
    for sql in triggers:
        op.execute(sql)


def downgrade() -> None:
    """Desfaz: apaga os triggers, os índices e a tabela de movimentações.

    Atenção: desfazer esta migração APAGA todo o histórico de movimentações.
    """
    if _nome_do_banco() == 'sqlite':
        op.execute('DROP TRIGGER IF EXISTS movimentacoes_impedir_alteracao')
        op.execute('DROP TRIGGER IF EXISTS movimentacoes_impedir_exclusao')
        # No SQLite, apagar a tabela confere as chaves estrangeiras linha a linha,
        # e um ajuste que aponta para outra movimentação impediria. Por isso,
        # primeiro desfazemos essas ligações (já sem o trigger que barra UPDATE).
        op.execute('UPDATE movimentacoes SET movimentacao_corrigida_id = NULL')
    else:
        op.execute('DROP TRIGGER IF EXISTS movimentacoes_impedir_mudanca ON movimentacoes')
        op.execute('DROP FUNCTION IF EXISTS movimentacoes_impedir_mudanca()')

    with op.batch_alter_table('movimentacoes', schema=None) as batch_op:
        batch_op.drop_index('ix_movimentacoes_tipo')
        batch_op.drop_index('ix_movimentacoes_produto_id_criado_em')
        batch_op.drop_index('ix_movimentacoes_criado_em')

    op.drop_table('movimentacoes')
