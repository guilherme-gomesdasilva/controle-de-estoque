"""Configurações da aplicação.

Os valores vêm das variáveis de ambiente ou do arquivo .env (nessa ordem
de prioridade). Assim, o mesmo código roda no seu computador (SQLite) e em
produção (PostgreSQL), mudando só a configuração, nunca o código.

São duas classes:
- `ConfiguracoesBanco`: só o necessário para falar com o banco. É o que o
  Alembic (migrações) usa, e ele não precisa da SECRET_KEY.
- `Configuracoes`: tudo o que a aplicação web precisa (banco + SECRET_KEY).
"""

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

TAMANHO_MINIMO_SECRET_KEY = 32


class ConfiguracoesBanco(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        # Ignora variáveis do .env que esta classe não conhece, em vez de dar erro.
        extra="ignore",
        # Se um valor for recusado, a mensagem de erro NÃO mostra o valor digitado.
        # Importante para não vazar a SECRET_KEY no terminal ou em logs.
        hide_input_in_errors=True,
    )

    # Endereço do banco. Padrão: um arquivo SQLite na pasta do projeto.
    database_url: str = "sqlite:///./estoque.db"


class Configuracoes(ConfiguracoesBanco):
    # Chave usada para assinar o login. Não tem um valor de exemplo de propósito:
    # uma chave "de exemplo" esquecida em produção deixaria o login inseguro.
    # Se ela não for informada, fica vazia e o validador abaixo recusa com uma
    # mensagem em português (validate_default=True faz o validador rodar mesmo assim).
    secret_key: str = Field(default="", validate_default=True)

    # Cookie de login só trafega por HTTPS (recomendado e padrão).
    # Chrome, Edge e Firefox aceitam isso também em http://localhost e
    # http://127.0.0.1. Só desligue (COOKIE_SEGURO=false) no desenvolvimento,
    # se o seu navegador não aceitar; em produção, nunca.
    cookie_seguro: bool = True

    @field_validator("secret_key")
    @classmethod
    def validar_secret_key(cls, valor: str) -> str:
        if len(valor) < TAMANHO_MINIMO_SECRET_KEY:
            raise ValueError(
                f"SECRET_KEY precisa ter pelo menos {TAMANHO_MINIMO_SECRET_KEY} caracteres. "
                'Gere uma com: python -c "import secrets; print(secrets.token_urlsafe(32))" '
                "e coloque no arquivo .env"
            )
        return valor


@lru_cache
def obter_configuracoes() -> Configuracoes:
    """Lê as configurações uma única vez e reaproveita nas chamadas seguintes."""
    return Configuracoes()
