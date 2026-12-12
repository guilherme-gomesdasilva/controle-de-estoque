"""Preparação compartilhada pelos testes (o pytest carrega este arquivo sozinho).

As variáveis de ambiente são definidas ANTES de importar a aplicação, para que
os testes nunca usem o seu banco real (estoque.db). Variáveis de ambiente têm
prioridade sobre o arquivo .env.
"""

import os

os.environ["DATABASE_URL"] = "sqlite://"  # banco SQLite em memória
os.environ["SECRET_KEY"] = "chave-de-teste-com-pelo-menos-32-caracteres"

from collections.abc import Iterator  # noqa: E402  (import depois de definir o ambiente)

import pytest  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import criar_engine  # noqa: E402
from app.models import Base  # noqa: E402


@pytest.fixture
def sessao() -> Iterator[Session]:
    """Entrega uma sessão ligada a um banco em memória novo, só deste teste.

    Cada teste ganha o próprio engine (e a própria conexão). Assim, nada que um
    teste faça, nem dados nem configurações da conexão, chega ao teste seguinte.
    """
    engine = criar_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as sessao_teste:
        yield sessao_teste
    engine.dispose()  # fecha a conexão; o banco em memória deixa de existir
