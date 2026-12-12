"""Testes das migrações (pasta alembic/).

Garantem que:
- as migrações criam e desfazem as tabelas sem erro;
- as migrações estão em dia com os models (ninguém esqueceu de gerar uma);
- o SQL gerado para o PostgreSQL (produção) é válido nos pontos sensíveis.
"""

import io
import re
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect

from app.database import criar_engine
from app.models import Base
from tests.alembic_teste import PASTA_DO_PROJETO, criar_config_alembic

@pytest.fixture
def url_banco_temporario(tmp_path) -> str:
    # Arquivo (e não memória): cada comando do Alembic abre a própria conexão.
    return f"sqlite:///{tmp_path / 'migracoes.db'}"


def test_upgrade_cria_e_downgrade_apaga_as_tabelas(url_banco_temporario):
    config = criar_config_alembic(url_banco_temporario)
    engine = criar_engine(url_banco_temporario)

    command.upgrade(config, "head")
    assert {"usuarios", "produtos", "movimentacoes"} <= set(inspect(engine).get_table_names())

    command.downgrade(config, "base")
    assert {"usuarios", "produtos", "movimentacoes"}.isdisjoint(inspect(engine).get_table_names())

    engine.dispose()


def test_migracoes_estao_em_dia_com_os_models(url_banco_temporario):
    command.upgrade(criar_config_alembic(url_banco_temporario), "head")
    engine = criar_engine(url_banco_temporario)

    with engine.connect() as conexao:
        contexto = MigrationContext.configure(conexao, opts={"compare_type": True, "compare_server_default": True})
        diferencas = compare_metadata(contexto, Base.metadata)

    engine.dispose()
    # Se falhar: algum model mudou sem migração. Rode:
    #   alembic revision --autogenerate -m "descricao"
    assert diferencas == []


def test_sql_do_postgresql_usa_true_como_padrao_de_ativo():
    # Modo "offline": só gera o SQL, sem conectar em nenhum PostgreSQL.
    saida_sql = io.StringIO()
    config = criar_config_alembic("postgresql+psycopg://usuario:senha@localhost/banco", saida_sql)

    command.upgrade(config, "head", sql=True)

    sql = saida_sql.getvalue()
    assert "CREATE TABLE usuarios" in sql
    assert "ativo BOOLEAN DEFAULT true NOT NULL" in sql
    assert "criado_em TIMESTAMP WITH TIME ZONE NOT NULL" in sql


def test_sql_do_postgresql_nao_usa_numero_como_padrao_de_booleano():
    """Rede de segurança para migrações futuras.

    Gerando migrações no SQLite, o Alembic escreve o padrão de colunas
    booleanas como sa.text('1') ou sa.text('0'), e o PostgreSQL recusa isso.
    Este teste olha o SQL de TODAS as migrações e falha se isso aparecer.
    Correção: trocar por sa.true() ou sa.false() na migração.
    """
    saida_sql = io.StringIO()
    config = criar_config_alembic("postgresql+psycopg://usuario:senha@localhost/banco", saida_sql)

    command.upgrade(config, "head", sql=True)

    padroes_invalidos = re.findall(r"BOOLEAN DEFAULT '?[01]'?", saida_sql.getvalue())
    assert padroes_invalidos == []


def test_migracoes_ligam_autoincrement_em_usuarios_no_sqlite(url_banco_temporario):
    command.upgrade(criar_config_alembic(url_banco_temporario), "head")
    engine = criar_engine(url_banco_temporario)

    with engine.connect() as conexao:
        sql_da_tabela = conexao.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE name = 'usuarios'"
        ).scalar_one()

    engine.dispose()
    assert "AUTOINCREMENT" in sql_da_tabela


def test_sql_do_postgresql_tem_as_regras_de_valores_nao_negativos():
    # O teste de "migrações em dia com os models" não compara CHECKs;
    # por isso conferimos aqui que eles estão no SQL de produção.
    saida_sql = io.StringIO()
    config = criar_config_alembic("postgresql+psycopg://usuario:senha@localhost/banco", saida_sql)

    command.upgrade(config, "head", sql=True)

    sql = saida_sql.getvalue()
    for regra in [
        "CONSTRAINT ck_produtos_custo_nao_negativo CHECK (custo_centavos >= 0)",
        "CONSTRAINT ck_produtos_preco_nao_negativo CHECK (preco_venda_centavos >= 0)",
        "CONSTRAINT ck_produtos_estoque_minimo_nao_negativo CHECK (estoque_minimo >= 0)",
        "CONSTRAINT ck_produtos_estoque_atual_nao_negativo CHECK (estoque_atual >= 0)",
    ]:
        assert regra in sql


def test_sql_do_postgresql_tem_as_regras_das_movimentacoes():
    saida_sql = io.StringIO()
    config = criar_config_alembic("postgresql+psycopg://usuario:senha@localhost/banco", saida_sql)

    command.upgrade(config, "head", sql=True)

    sql = saida_sql.getvalue()
    for regra in [
        "ck_movimentacoes_sinal_da_quantidade",
        "ck_movimentacoes_motivo_so_em_perda",
        "ck_movimentacoes_observacao_obrigatoria",
        "ck_movimentacoes_observacao_nao_vazia",
        "ck_movimentacoes_correcao_so_em_ajuste",
        "ck_movimentacoes_custo_nao_negativo",
        "ck_movimentacoes_preco_nao_negativo",
        "ck_movimentacoes_estoque_apos_nao_negativo",
        "ck_movimentacoes_tipo_valido",
        "ck_movimentacoes_motivo_perda_valido",
        "fk_movimentacoes_produto_id_produtos",
        "fk_movimentacoes_usuario_id_usuarios",
    ]:
        assert f"CONSTRAINT {regra}" in sql
    assert "ON DELETE RESTRICT" in sql


def test_migracoes_criam_os_triggers_que_barram_mudancas(url_banco_temporario):
    command.upgrade(criar_config_alembic(url_banco_temporario), "head")
    engine = criar_engine(url_banco_temporario)

    with engine.connect() as conexao:
        triggers = conexao.exec_driver_sql(
            "SELECT name FROM sqlite_master WHERE type = 'trigger' ORDER BY name"
        ).scalars().all()

    engine.dispose()
    assert triggers == ["movimentacoes_impedir_alteracao", "movimentacoes_impedir_exclusao"]


def test_downgrade_funciona_com_ajuste_apontando_para_outra_movimentacao(url_banco_temporario):
    config = criar_config_alembic(url_banco_temporario)
    command.upgrade(config, "head")
    engine = criar_engine(url_banco_temporario)
    with engine.begin() as conexao:
        conexao.exec_driver_sql(
            "INSERT INTO usuarios (id, nome_usuario, nome, senha_hash, criado_em)"
            " VALUES (1, 'maria', 'Maria', 'hash', '2026-01-01')"
        )
        conexao.exec_driver_sql(
            "INSERT INTO produtos (id, nome, categoria, codigo_interno, custo_centavos,"
            " preco_venda_centavos, estoque_atual, criado_em, atualizado_em)"
            " VALUES (1, 'Cabo', 'Cabos', 'CAB-001', 850, 1990, 5, '2026-01-01', '2026-01-01')"
        )
        conexao.exec_driver_sql(
            "INSERT INTO movimentacoes (id, produto_id, tipo, quantidade, custo_unitario_centavos,"
            " preco_unitario_centavos, estoque_apos, usuario_id, criado_em)"
            " VALUES (1, 1, 'entrada', 10, 850, 1990, 10, 1, '2026-01-01')"
        )
        conexao.exec_driver_sql(
            "INSERT INTO movimentacoes (id, produto_id, tipo, quantidade, observacao,"
            " movimentacao_corrigida_id, custo_unitario_centavos, preco_unitario_centavos,"
            " estoque_apos, usuario_id, criado_em)"
            " VALUES (2, 1, 'ajuste', -5, 'Eram 5', 1, 850, 1990, 5, 1, '2026-01-02')"
        )
    engine.dispose()

    command.downgrade(config, "base")  # não pode dar erro

    engine = criar_engine(url_banco_temporario)
    assert inspect(engine).get_table_names() == ["alembic_version"]
    engine.dispose()


def test_sql_do_postgresql_cria_os_triggers_que_barram_mudancas():
    saida_sql = io.StringIO()
    config = criar_config_alembic("postgresql+psycopg://usuario:senha@localhost/banco", saida_sql)

    command.upgrade(config, "head", sql=True)

    sql = saida_sql.getvalue()
    assert "CREATE FUNCTION movimentacoes_impedir_mudanca() RETURNS trigger" in sql
    assert "BEFORE UPDATE OR DELETE ON movimentacoes" in sql
    assert "FOR EACH ROW EXECUTE FUNCTION movimentacoes_impedir_mudanca()" in sql


def test_sql_do_postgresql_do_downgrade_apaga_triggers_e_funcao():
    saida_sql = io.StringIO()
    config = criar_config_alembic("postgresql+psycopg://usuario:senha@localhost/banco", saida_sql)

    command.downgrade(config, "head:base", sql=True)

    sql = saida_sql.getvalue()
    assert "DROP TRIGGER IF EXISTS movimentacoes_impedir_mudanca ON movimentacoes" in sql
    assert "DROP FUNCTION IF EXISTS movimentacoes_impedir_mudanca()" in sql


def test_sql_do_postgresql_faz_o_trigger_responder_com_erro_de_integridade():
    # Sem o ERRCODE, o PostgreSQL responde com o código genérico P0001, que
    # chega ao Python como ProgrammingError; com ele, chega como IntegrityError,
    # igual ao SQLite.
    saida_sql = io.StringIO()
    config = criar_config_alembic("postgresql+psycopg://usuario:senha@localhost/banco", saida_sql)

    command.upgrade(config, "head", sql=True)

    sql = saida_sql.getvalue()
    ultima_funcao = sql[sql.rindex("CREATE OR REPLACE FUNCTION movimentacoes_impedir_mudanca()"):]
    assert ultima_funcao.count("USING ERRCODE = 'integrity_constraint_violation'") == 2
