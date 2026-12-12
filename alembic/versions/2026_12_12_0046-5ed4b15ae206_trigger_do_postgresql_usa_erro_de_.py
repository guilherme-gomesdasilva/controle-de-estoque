"""trigger do postgresql usa erro de integridade

Revision ID: 5ed4b15ae206
Revises: 4023e9d608b1
Create Date: 2026-12-12 00:46:00.000000

Por quê: no PostgreSQL, o trigger que impede alterar ou apagar movimentações
usava RAISE EXCEPTION sem código de erro. O banco então responde com o código
genérico P0001, que o SQLAlchemy entrega como ProgrammingError ("SQL errado").
No SQLite, o mesmo bloqueio chega como IntegrityError ("regra do banco
violada"). Esta migração faz o PostgreSQL usar o código de violação de
integridade (23000), para os dois bancos se comportarem igual.

Só muda a função do trigger no PostgreSQL. No SQLite não há nada a fazer.
"""
from typing import Sequence, Union

from alembic import op


# Identificação desta migração e de qual ela vem depois.
revision: str = '5ed4b15ae206'
down_revision: Union[str, Sequence[str], None] = '4023e9d608b1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# Cópia das mensagens de app/models/movimentacao.py (uma migração guarda o SQL
# da época dela, mesmo que o código da aplicação mude depois).
MENSAGEM_ALTERACAO = "Movimentações não podem ser alteradas. Para corrigir, registre um ajuste."
MENSAGEM_EXCLUSAO = "Movimentações não podem ser apagadas. Para corrigir, registre um ajuste."


def _funcao(com_codigo_de_integridade: bool) -> str:
    """SQL da função do trigger; CREATE OR REPLACE troca a função sem recriar o trigger."""
    codigo = " USING ERRCODE = 'integrity_constraint_violation'" if com_codigo_de_integridade else ""
    return f"""CREATE OR REPLACE FUNCTION movimentacoes_impedir_mudanca() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        RAISE EXCEPTION '{MENSAGEM_ALTERACAO}'{codigo};
    END IF;
    RAISE EXCEPTION '{MENSAGEM_EXCLUSAO}'{codigo};
END;
$$"""


def _banco_e_postgresql() -> bool:
    return op.get_context().dialect.name == 'postgresql'


def upgrade() -> None:
    """Passa a responder com erro de integridade (código 23000)."""
    if _banco_e_postgresql():
        op.execute(_funcao(com_codigo_de_integridade=True))


def downgrade() -> None:
    """Volta à função original, sem código de erro."""
    if _banco_e_postgresql():
        op.execute(_funcao(com_codigo_de_integridade=False))
