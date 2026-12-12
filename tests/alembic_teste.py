"""Configuração do Alembic para os testes (usada pelo conftest e pelos testes de migração)."""

import io
from pathlib import Path

from alembic.config import Config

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
