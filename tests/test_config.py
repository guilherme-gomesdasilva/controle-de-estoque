"""Testes das configurações (app/config.py)."""

import pytest
from pydantic import ValidationError

from app.config import Configuracoes

CHAVE_VALIDA = "x" * 32


def test_usa_sqlite_local_quando_database_url_nao_e_informada(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)

    # _env_file=None: ignora o arquivo .env, para o teste não depender dele.
    configuracoes = Configuracoes(_env_file=None, secret_key=CHAVE_VALIDA)

    assert configuracoes.database_url == "sqlite:///./estoque.db"


def test_le_database_url_da_variavel_de_ambiente(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://usuario:senha@host:5432/banco")

    configuracoes = Configuracoes(_env_file=None, secret_key=CHAVE_VALIDA)

    assert configuracoes.database_url == "postgresql+psycopg://usuario:senha@host:5432/banco"


def test_recusa_iniciar_sem_secret_key(monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)

    with pytest.raises(ValidationError, match="SECRET_KEY precisa ter pelo menos 32 caracteres"):
        Configuracoes(_env_file=None)


@pytest.mark.parametrize("chave_fraca", ["", "troque-isto", "x" * 31])
def test_recusa_secret_key_curta(chave_fraca):
    with pytest.raises(ValidationError, match="SECRET_KEY precisa ter pelo menos 32 caracteres"):
        Configuracoes(_env_file=None, secret_key=chave_fraca)


def test_erro_da_secret_key_nao_mostra_o_valor_digitado():
    chave_curta_secreta = "minha-chave-secreta-curta"

    with pytest.raises(ValidationError) as erro:
        Configuracoes(_env_file=None, secret_key=chave_curta_secreta)

    assert "SECRET_KEY precisa ter pelo menos 32 caracteres" in str(erro.value)
    assert chave_curta_secreta not in str(erro.value)


def test_ignora_variaveis_desconhecidas_no_arquivo_env(tmp_path, monkeypatch):
    monkeypatch.delenv("SECRET_KEY", raising=False)
    arquivo_env = tmp_path / ".env"
    arquivo_env.write_text(
        f"SECRET_KEY={CHAVE_VALIDA}\nVARIAVEL_QUE_A_APLICACAO_NAO_USA=qualquer\n",
        encoding="utf-8",
    )

    configuracoes = Configuracoes(_env_file=arquivo_env)

    assert configuracoes.secret_key == CHAVE_VALIDA
