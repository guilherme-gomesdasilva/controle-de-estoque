"""Preparação compartilhada pelos testes (o pytest carrega este arquivo sozinho).

As variáveis de ambiente são definidas ANTES de importar a aplicação, para que
os testes nunca usem o seu banco real (estoque.db). Variáveis de ambiente têm
prioridade sobre o arquivo .env.
"""

import os

os.environ["DATABASE_URL"] = "sqlite://"  # banco SQLite em memória
os.environ["SECRET_KEY"] = "chave-de-teste-com-pelo-menos-32-caracteres"
os.environ["COOKIE_SEGURO"] = "true"  # os testes conferem o cookie seguro

from collections.abc import Iterator  # noqa: E402  (import depois de definir o ambiente)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import criar_engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Usuario  # noqa: E402
from app.services.usuarios import criar_usuario  # noqa: E402
from tests.dados_teste import SENHA_MARIA  # noqa: E402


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


@pytest.fixture
def cliente(sessao, monkeypatch) -> Iterator[TestClient]:
    """Cliente HTTP para chamar a API nos testes, usando o banco do teste.

    dependency_overrides troca o get_db da aplicação pela sessão do teste.
    O monkeypatch desfaz essa troca no fim do teste, mesmo se algo der errado.
    O endereço é https porque o cookie de login só trafega por HTTPS.
    """
    monkeypatch.setitem(app.dependency_overrides, get_db, lambda: sessao)
    with TestClient(app, base_url="https://testserver") as cliente_teste:
        yield cliente_teste


@pytest.fixture
def maria(sessao) -> Usuario:
    """Usuária de exemplo já cadastrada (login "maria", senha SENHA_MARIA)."""
    return criar_usuario(sessao, "maria", "Maria Silva", SENHA_MARIA)


@pytest.fixture
def cliente_logado(cliente, maria) -> TestClient:
    """Cliente que já fez login como maria (o cookie fica guardado nele)."""
    resposta = cliente.post("/api/auth/login", json={"nome_usuario": "maria", "senha": SENHA_MARIA})
    assert resposta.status_code == 200
    return cliente
