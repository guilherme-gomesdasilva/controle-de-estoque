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
from alembic import command  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import Engine, make_url, text  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import criar_engine, get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base, Usuario  # noqa: E402
from app.services.usuarios import criar_usuario  # noqa: E402
from tests.alembic_teste import criar_config_alembic  # noqa: E402
from tests.dados_teste import SENHA_MARIA  # noqa: E402

# Por padrão os testes usam SQLite em memória (rápido, não precisa instalar
# nada). Com TESTE_DATABASE_URL, a mesma suíte roda num PostgreSQL de teste
# (é o que o CI faz), para conferir que tudo funciona igual em produção.
#   Ex.: postgresql+psycopg://estoque:senha@127.0.0.1:5433/estoque_teste
URL_POSTGRES_DE_TESTE = os.environ.get("TESTE_DATABASE_URL")


def pytest_collection_modifyitems(config, items):
    """No PostgreSQL, pula os testes marcados como só do SQLite."""
    if not URL_POSTGRES_DE_TESTE:
        return
    pular = pytest.mark.skip(reason="teste específico do SQLite")
    for item in items:
        if "so_sqlite" in item.keywords:
            item.add_marker(pular)


@pytest.fixture
def sessao(request) -> Iterator[Session]:
    """Entrega uma sessão de banco limpa, só deste teste."""
    if URL_POSTGRES_DE_TESTE:
        yield from _sessao_postgres(request.getfixturevalue("engine_postgres"))
    else:
        yield from _sessao_sqlite()


def _sessao_sqlite() -> Iterator[Session]:
    """Banco em memória novo para cada teste.

    Cada teste ganha o próprio engine (e a própria conexão). Assim, nada que um
    teste faça, nem dados nem configurações da conexão, chega ao teste seguinte.
    """
    engine = criar_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as sessao_teste:
        yield sessao_teste
    engine.dispose()  # fecha a conexão; o banco em memória deixa de existir


def _sessao_postgres(engine: Engine) -> Iterator[Session]:
    """Sessão dentro de uma transação que é desfeita no fim do teste.

    Recriar o banco a cada teste seria lento. Em vez disso, o teste inteiro
    roda dentro de uma transação aberta aqui, desfeita (rollback) no fim: o
    próximo teste encontra o banco vazio de novo.

    Com join_transaction_mode="create_savepoint", a sessão marca um "ponto de
    retorno" (savepoint) dentro dessa transação: o commit() do código confirma
    só até esse ponto, e o rollback() do código volta até ele, sem desfazer a
    transação de fora. Detalhe: os números de id (sequências do PostgreSQL)
    não voltam no rollback; por isso nenhum teste deve contar com id 1.
    """
    with engine.connect() as conexao:
        transacao = conexao.begin()
        with Session(bind=conexao, join_transaction_mode="create_savepoint") as sessao_teste:
            yield sessao_teste
        transacao.rollback()


@pytest.fixture(scope="session")
def engine_postgres() -> Iterator[Engine]:
    """Prepara o PostgreSQL de teste uma vez por rodada: apaga tudo e roda as migrações.

    Usa as migrações do Alembic (e não create_all), como em produção: assim
    elas também são testadas, com triggers e tudo.
    """
    url = make_url(URL_POSTGRES_DE_TESTE)
    if url.get_backend_name() != "postgresql":
        pytest.exit("TESTE_DATABASE_URL precisa ser um endereço do PostgreSQL (postgresql+psycopg://...).")

    engine = criar_engine(URL_POSTGRES_DE_TESTE)
    with engine.begin() as conexao:
        # Trava de segurança: este preparo APAGA o banco. Por isso pergunta ao
        # próprio banco, nesta mesma conexão, qual é o nome dele. Conferir só o
        # endereço não basta: um parâmetro no fim (ex.: ?dbname=producao) pode
        # levar a conexão para outro banco.
        nome = conexao.execute(text("SELECT current_database()")).scalar_one()
        if not nome.endswith("_teste") or nome != url.database:
            pytest.exit(f"Os testes só apagam bancos terminados em _teste; a conexão foi para {nome!r}.")
        conexao.execute(text("DROP SCHEMA public CASCADE"))
        conexao.execute(text("CREATE SCHEMA public"))
    command.upgrade(criar_config_alembic(URL_POSTGRES_DE_TESTE), "head")
    yield engine
    engine.dispose()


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
