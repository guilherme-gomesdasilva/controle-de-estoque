"""Testes da conexão com o banco (app/database.py)."""

import pytest
from sqlalchemy import text
from sqlalchemy.pool import StaticPool

from app.database import criar_engine, get_db


def test_sessao_de_teste_consegue_consultar_o_banco(sessao):
    resultado = sessao.execute(text("SELECT 1")).scalar_one()

    assert resultado == 1


@pytest.mark.so_sqlite
def test_sqlite_verifica_chaves_estrangeiras(sessao):
    # Sem o "PRAGMA foreign_keys=ON", o SQLite devolveria 0 aqui.
    ligado = sessao.execute(text("PRAGMA foreign_keys")).scalar_one()

    assert ligado == 1


def test_get_db_entrega_uma_sessao_que_funciona():
    gerador = get_db()
    sessao = next(gerador)

    assert sessao.execute(text("SELECT 1")).scalar_one() == 1

    gerador.close()  # simula o fim da requisição: a sessão é fechada


@pytest.mark.parametrize("url_em_memoria", ["sqlite://", "sqlite:///:memory:", "sqlite+pysqlite:///:memory:"])
def test_banco_em_memoria_usa_uma_unica_conexao_compartilhada(url_em_memoria):
    engine = criar_engine(url_em_memoria)

    assert isinstance(engine.pool, StaticPool)

    engine.dispose()


def test_banco_em_arquivo_nao_usa_conexao_compartilhada(tmp_path):
    engine = criar_engine(f"sqlite:///{tmp_path / 'teste.db'}")

    assert not isinstance(engine.pool, StaticPool)

    engine.dispose()


def test_lower_do_sqlite_conhece_acentos(sessao):
    assert sessao.execute(text("SELECT lower('PELÍCULAS ÇÃO')")).scalar_one() == "películas ção"
    assert sessao.execute(text("SELECT lower(NULL)")).scalar_one() is None
