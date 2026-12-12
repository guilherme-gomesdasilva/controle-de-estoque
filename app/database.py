"""Conexão com o banco de dados.

- `engine`: a "porta de entrada" para o banco (sabe como se conectar).
- `SessionLocal`: fábrica de sessões. Uma sessão é uma conversa com o banco,
  na qual fazemos consultas e salvamos alterações (commit).
- `get_db`: dependência do FastAPI que entrega uma sessão para cada requisição
  e a fecha no final.
"""

from collections.abc import Iterator

from sqlalchemy import Engine, create_engine, event, make_url
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import ConfiguracoesBanco


def _ativar_chaves_estrangeiras(conexao_dbapi, _registro_conexao) -> None:
    # O SQLite, por padrão, NÃO verifica chaves estrangeiras (por exemplo,
    # deixaria criar uma movimentação de um produto que não existe).
    # Este comando liga essa verificação em cada nova conexão.
    cursor = conexao_dbapi.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def criar_engine(database_url: str) -> Engine:
    """Cria o engine, com os ajustes necessários quando o banco é SQLite."""
    # make_url separa a URL em partes (tipo de banco, nome do banco...),
    # para não dependermos de comparar o texto exato.
    url = make_url(database_url)
    if url.get_backend_name() != "sqlite":
        # PostgreSQL e outros: as opções padrão já servem.
        return create_engine(url)

    opcoes = {
        # O FastAPI pode usar a mesma conexão em threads diferentes;
        # sem isto, o SQLite reclama.
        "connect_args": {"check_same_thread": False},
    }
    if url.database in (None, "", ":memory:"):
        # Banco em memória (usado nos testes): cada conexão nova seria um
        # banco vazio diferente. O StaticPool faz todos usarem a mesma conexão.
        opcoes["poolclass"] = StaticPool

    engine = create_engine(url, **opcoes)
    event.listen(engine, "connect", _ativar_chaves_estrangeiras)
    return engine


# Só precisa do endereço do banco (não da SECRET_KEY). Assim o Alembic pode
# usar este arquivo. create_engine não conecta ainda: a conexão só é aberta
# na primeira consulta.
engine = criar_engine(ConfiguracoesBanco().database_url)
SessionLocal = sessionmaker(bind=engine)


def get_db() -> Iterator[Session]:
    """Entrega uma sessão do banco para a rota e garante que ela seja fechada."""
    with SessionLocal() as sessao:
        yield sessao
