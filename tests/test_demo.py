"""Testes do site de demonstração (app/demo.py, app/routers/demo.py)."""

from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import func, select

import app.main
from app.config import Configuracoes, ConfiguracoesBanco, obter_configuracoes
from app.dependencias import NOME_COOKIE_SESSAO
from app.datas import FUSO_DA_LOJA
from app.demo import MOVIMENTACOES, NOME_USUARIO_VISITANTE, PRODUTOS, preencher_demonstracao
from app.models import Movimentacao, Produto, Usuario
from app.services.movimentacoes import estoque_pelas_movimentacoes
from app.seguranca import criar_token_sessao, ler_token_sessao
from app.services.usuarios import criar_usuario

# Um momento fixo, para os testes não dependerem da hora em que rodam.
AGORA = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)


@pytest.fixture
def demonstracao_ligada(monkeypatch):
    """Liga o MODO_DEMO só durante o teste (o monkeypatch desfaz no fim)."""
    monkeypatch.setattr(obter_configuracoes(), "modo_demo", True)


# --- Dados de exemplo ------------------------------------------------------


def test_preenche_banco_vazio_com_visitante_produtos_e_movimentacoes(sessao):
    assert preencher_demonstracao(sessao, agora=AGORA) is True

    visitante = sessao.scalar(select(Usuario))
    assert (visitante.nome_usuario, visitante.nome) == (NOME_USUARIO_VISITANTE, "Visitante")
    assert sessao.scalar(select(func.count()).select_from(Produto)) == len(PRODUTOS)
    movimentacoes = sessao.scalars(select(Movimentacao).order_by(Movimentacao.id)).all()
    assert len(movimentacoes) == len(MOVIMENTACOES)
    assert all(m.usuario_id == visitante.id for m in movimentacoes)


def test_estoque_de_exemplo_bate_com_as_movimentacoes(sessao):
    preencher_demonstracao(sessao, agora=AGORA)

    for produto in sessao.scalars(select(Produto)):
        assert produto.estoque_atual == estoque_pelas_movimentacoes(sessao, produto.id)
    # Alguns produtos começam abaixo do mínimo, para a tela de estoque ter alertas.
    abaixo = [p for p in sessao.scalars(select(Produto)) if p.estoque_atual < p.estoque_minimo]
    assert len(abaixo) >= 2


@pytest.mark.parametrize(
    "agora, ontem_na_loja",
    [
        (AGORA, date(2026, 12, 10)),
        # 02:30 em UTC ainda é dia 10 em São Paulo (23:30): "ontem" é dia 9.
        (datetime(2026, 12, 11, 2, 30, tzinfo=timezone.utc), date(2026, 12, 9)),
    ],
)
def test_movimentacoes_de_exemplo_ficam_nos_dias_anteriores_em_ordem(sessao, agora, ontem_na_loja):
    preencher_demonstracao(sessao, agora=agora)

    datas = [m.criado_em for m in sessao.scalars(select(Movimentacao).order_by(Movimentacao.id))]
    assert datas == sorted(datas)  # a ordem de registro é a ordem das datas
    dias_na_loja = [d.astimezone(FUSO_DA_LOJA).date() for d in datas]
    assert dias_na_loja[0] == ontem_na_loja - timedelta(days=9)  # a primeira, 9 dias antes de ontem
    assert dias_na_loja[-1] == ontem_na_loja  # a última, ontem (nada de hoje ou do futuro)
    assert datas[-1] < agora


def test_nao_mexe_num_banco_que_ja_tem_usuario(sessao):
    criar_usuario(sessao, "maria", "Maria Silva", "senha-da-maria-123")

    assert preencher_demonstracao(sessao, agora=AGORA) is False
    assert sessao.scalar(select(func.count()).select_from(Produto)) == 0


def test_preencher_de_novo_nao_duplica_nada(sessao):
    preencher_demonstracao(sessao, agora=AGORA)

    assert preencher_demonstracao(sessao, agora=AGORA) is False
    assert sessao.scalar(select(func.count()).select_from(Movimentacao)) == len(MOVIMENTACOES)


# --- Configuração ------------------------------------------------------------


def test_modo_demo_vem_desligado():
    assert Configuracoes(_env_file=None, secret_key="x" * 32).modo_demo is False


def test_modo_demo_recusa_banco_que_nao_seja_sqlite():
    with pytest.raises(ValidationError, match="MODO_DEMO só funciona com um banco SQLite"):
        Configuracoes(
            _env_file=None,
            secret_key="x" * 32,
            modo_demo=True,
            database_url="postgresql+psycopg://usuario:senha@host:5432/banco",
        )


def test_migracoes_tambem_recusam_modo_demo_fora_do_sqlite():
    # O Alembic lê ConfiguracoesBanco (sem SECRET_KEY): a trava vale lá também,
    # então as migrações nem começam no banco de verdade.
    with pytest.raises(ValidationError, match="MODO_DEMO só funciona com um banco SQLite"):
        ConfiguracoesBanco(
            _env_file=None, modo_demo=True, database_url="postgresql+psycopg://usuario:senha@host:5432/banco"
        )


def test_modo_demo_aceita_sqlite():
    configuracoes = Configuracoes(
        _env_file=None, secret_key="x" * 32, modo_demo=True, database_url="sqlite:////tmp/demo.db"
    )
    assert configuracoes.modo_demo is True


# --- Rotas ---------------------------------------------------------------------


def test_site_de_verdade_diz_que_nao_e_demonstracao(cliente):
    assert cliente.get("/api/demo").json() == {"ativa": False}


def test_site_de_verdade_nao_tem_entrada_de_visitante(cliente, sessao):
    preencher_demonstracao(sessao, agora=AGORA)  # mesmo com a conta de visitante no banco

    resposta = cliente.post("/api/demo/entrar")

    assert resposta.status_code == 404
    assert NOME_COOKIE_SESSAO not in resposta.cookies
    assert cliente.get("/api/auth/eu").status_code == 401


def test_visitante_entra_sem_senha_na_demonstracao(cliente, sessao, demonstracao_ligada):
    preencher_demonstracao(sessao, agora=AGORA)
    assert cliente.get("/api/demo").json() == {"ativa": True}

    resposta = cliente.post("/api/demo/entrar")

    assert resposta.status_code == 200
    assert NOME_COOKIE_SESSAO in resposta.cookies
    assert resposta.json()["nome"] == "Visitante"
    assert cliente.get("/api/auth/eu").json()["nome_usuario"] == NOME_USUARIO_VISITANTE
    assert len(cliente.get("/api/estoque").json()) == len(PRODUTOS)


def test_visitante_antes_dos_dados_de_exemplo_recebe_aviso(cliente, demonstracao_ligada):
    resposta = cliente.post("/api/demo/entrar")

    assert resposta.status_code == 503
    assert resposta.json() == {"detail": "A demonstração ainda está sendo preparada. Tente de novo em instantes."}


def test_entrada_de_visitante_recusa_pedido_de_outro_site(cliente, sessao, demonstracao_ligada):
    preencher_demonstracao(sessao, agora=AGORA)

    resposta = cliente.post("/api/demo/entrar", headers={"Origin": "https://outro-site.example"})

    assert resposta.status_code == 403


def test_login_da_demonstracao_nao_vale_no_sistema_de_verdade(monkeypatch):
    # Mesmo com a mesma SECRET_KEY nos dois sites: o token diz para qual site vale.
    monkeypatch.setattr(obter_configuracoes(), "modo_demo", True)
    token_da_demonstracao = criar_token_sessao(1)
    assert ler_token_sessao(token_da_demonstracao) == 1  # vale na própria demonstração

    monkeypatch.setattr(obter_configuracoes(), "modo_demo", False)

    assert ler_token_sessao(token_da_demonstracao) is None
    assert ler_token_sessao(criar_token_sessao(1)) == 1


def test_login_do_sistema_de_verdade_nao_vale_na_demonstracao(monkeypatch):
    token_do_sistema = criar_token_sessao(1)

    monkeypatch.setattr(obter_configuracoes(), "modo_demo", True)

    assert ler_token_sessao(token_do_sistema) is None


# --- Início do servidor --------------------------------------------------------


@pytest.mark.parametrize("ligada", [True, False])
def test_servidor_preenche_a_demonstracao_ao_iniciar_so_no_modo_demo(sessao, monkeypatch, ligada):
    chamadas = []
    monkeypatch.setattr(obter_configuracoes(), "modo_demo", ligada)
    monkeypatch.setattr(app.main, "preencher_demonstracao", lambda s: chamadas.append(s))

    @contextmanager
    def sessao_do_teste():
        yield sessao

    monkeypatch.setattr(app.main, "SessionLocal", sessao_do_teste)

    with TestClient(app.main.app):  # o "with" faz o servidor rodar o início e o fim
        pass

    assert chamadas == ([sessao] if ligada else [])
