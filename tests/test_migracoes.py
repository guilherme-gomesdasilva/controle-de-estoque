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
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from sqlalchemy import inspect

from app.database import criar_engine
from app.models import Base

PASTA_DO_PROJETO = Path(__file__).resolve().parent.parent


def criar_config_alembic(database_url: str, saida_sql: io.StringIO | None = None) -> Config:
    """Configuração do Alembic apontando para o banco indicado.

    Não usa o alembic.ini de propósito: assim o Alembic não mexe nos logs
    do pytest. Só precisamos dizer onde estão as migrações.
    """
    config = Config(output_buffer=saida_sql)
    config.set_main_option("script_location", str(PASTA_DO_PROJETO / "alembic"))
    config.attributes["database_url"] = database_url  # lido pelo alembic/env.py
    return config


@pytest.fixture
def url_banco_temporario(tmp_path) -> str:
    # Arquivo (e não memória): cada comando do Alembic abre a própria conexão.
    return f"sqlite:///{tmp_path / 'migracoes.db'}"


def test_upgrade_cria_e_downgrade_apaga_as_tabelas(url_banco_temporario):
    config = criar_config_alembic(url_banco_temporario)
    engine = criar_engine(url_banco_temporario)

    command.upgrade(config, "head")
    assert {"usuarios", "produtos"} <= set(inspect(engine).get_table_names())

    command.downgrade(config, "base")
    assert {"usuarios", "produtos"}.isdisjoint(inspect(engine).get_table_names())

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
