"""Configuração do Alembic (roda a cada comando `alembic ...`).

O que este arquivo faz:
1. Descobre o endereço do banco pela variável DATABASE_URL (a mesma da aplicação).
2. Mostra ao Alembic as tabelas definidas em app/models, para ele comparar
   com o banco e gerar as migrações automaticamente (--autogenerate).
"""

from logging.config import fileConfig

from alembic import context

from app.config import ConfiguracoesBanco
from app.database import criar_engine
from app.models import Base
from app.models.tipos import DataHoraUTC

config = context.config

# Liga os logs definidos no alembic.ini (o que aparece no terminal).
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Estrutura das tabelas que o Alembic usa para comparar com o banco.
target_metadata = Base.metadata

# Prioridade: URL passada por código (usada nos testes); senão, a DATABASE_URL.
database_url = config.attributes.get("database_url") or ConfiguracoesBanco().database_url

def renderizar_tipo(tipo_item, objeto, _contexto):
    """Escreve nossos tipos próprios como tipos padrão do SQLAlchemy.

    Sem isto, as migrações geradas importariam `app.models.tipos`, e uma
    migração antiga quebraria se um dia esse código mudasse.
    No banco, DataHoraUTC é só uma coluna de data e hora com fuso.
    """
    if tipo_item == "type" and isinstance(objeto, DataHoraUTC):
        return "sa.DateTime(timezone=True)"
    return False  # False = deixa o Alembic escrever do jeito normal


OPCOES_COMUNS = {
    "target_metadata": target_metadata,
    "render_item": renderizar_tipo,
    # O SQLite não sabe alterar colunas de uma tabela que já existe. Com o
    # "batch", o Alembic recria a tabela por baixo dos panos. No PostgreSQL,
    # nada muda.
    "render_as_batch": True,
    # Também detecta mudança de tipo de coluna (ex.: String(50) -> String(80)).
    "compare_type": True,
    # Também detecta mudança no valor padrão de uma coluna (server_default).
    "compare_server_default": True,
}


def rodar_migracoes_offline() -> None:
    """Gera o SQL sem conectar no banco (comando com --sql)."""
    context.configure(url=database_url, literal_binds=True, **OPCOES_COMUNS)
    with context.begin_transaction():
        context.run_migrations()


def rodar_migracoes_online() -> None:
    """Conecta no banco e aplica as migrações."""
    engine = criar_engine(database_url)
    with engine.connect() as conexao:
        context.configure(connection=conexao, **OPCOES_COMUNS)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


if context.is_offline_mode():
    rodar_migracoes_offline()
else:
    rodar_migracoes_online()
