"""Vendas ao mesmo tempo não deixam o estoque negativo (só no PostgreSQL).

No SQLite, só uma conexão escreve por vez: a disputa nunca acontece de
verdade. No PostgreSQL (produção), duas vendas do último item podem chegar
juntas. A regra é: só uma leva; a outra recebe "Estoque insuficiente".

Este teste roda só com TESTE_DATABASE_URL (veja o conftest.py), e cada venda
usa a própria conexão, como duas requisições de verdade.
"""

import os
import threading
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.models import Produto, Usuario
from app.services.movimentacoes import (
    EstoqueInsuficiente,
    estoque_pelas_movimentacoes,
    registrar_movimentacao,
)

pytestmark = pytest.mark.skipif(
    not os.environ.get("TESTE_DATABASE_URL"), reason="precisa de PostgreSQL (TESTE_DATABASE_URL)"
)

ESTOQUE_INICIAL = 10
VENDAS_AO_MESMO_TEMPO = 20
# Limite de espera (segundos): se algo der errado, o teste falha em vez de travar.
ESPERA_MAXIMA = 30


@pytest.fixture
def dados_gravados(engine_postgres):
    """Produto e usuário gravados de verdade (commit), visíveis a todas as conexões.

    Aqui não dá para usar a transação desfeita no fim (fixture `sessao`): cada
    venda abre a própria conexão e só enxerga o que foi gravado. Por isso, no
    fim, o TRUNCATE esvazia as tabelas para os próximos testes. O finally
    garante a limpeza mesmo se o próprio preparo falhar no meio.
    """
    try:
        with Session(engine_postgres) as sessao:
            usuario = Usuario(nome_usuario="caixa", nome="Caixa", senha_hash="hash-qualquer")
            produto = Produto(
                nome="Cabo USB-C 1m", categoria="Cabos", codigo_interno="CAB-001",
                custo_centavos=850, preco_venda_centavos=1990,
            )
            sessao.add_all([usuario, produto])
            sessao.commit()
            registrar_movimentacao(sessao, usuario, produto.id, "entrada", ESTOQUE_INICIAL)
            ids = (produto.id, usuario.id)
        yield ids
    finally:
        with engine_postgres.begin() as conexao:
            # TRUNCATE esvazia a tabela sem apagar linha por linha, então não
            # dispara o trigger que impede apagar movimentações. Só os testes fazem isso.
            conexao.execute(text("TRUNCATE movimentacoes, produtos, usuarios RESTART IDENTITY"))


def test_vendas_ao_mesmo_tempo_nunca_deixam_o_estoque_negativo(engine_postgres, dados_gravados):
    produto_id, usuario_id = dados_gravados
    # Uma conexão para cada venda (o engine padrão abre no máximo 15). O
    # statement_timeout faz o banco desistir de um comando preso, em vez de travar.
    engine = create_engine(
        engine_postgres.url,
        pool_size=VENDAS_AO_MESMO_TEMPO,
        connect_args={"options": f"-c statement_timeout={ESPERA_MAXIMA * 1000}"},
    )
    # A "largada": todas as vendas esperam aqui e saem juntas. Com timeout: se
    # uma venda falhar antes de chegar, as outras não ficam esperando para sempre.
    largada = threading.Barrier(VENDAS_AO_MESMO_TEMPO, timeout=ESPERA_MAXIMA)

    def vender_uma_unidade() -> str:
        with Session(engine) as sessao:
            usuario = sessao.get(Usuario, usuario_id)
            largada.wait()
            try:
                registrar_movimentacao(sessao, usuario, produto_id, "saida", 1)
                return "vendeu"
            except EstoqueInsuficiente:
                return "recusada"

    try:
        with ThreadPoolExecutor(max_workers=VENDAS_AO_MESMO_TEMPO) as executor:
            vendas = [executor.submit(vender_uma_unidade) for _ in range(VENDAS_AO_MESMO_TEMPO)]
            # result() devolve o que a venda retornou, ou repete aqui o erro
            # que ela teve: um erro inesperado faz o teste falhar na hora.
            resultados = [venda.result(timeout=ESPERA_MAXIMA) for venda in vendas]
    finally:
        engine.dispose()

    assert resultados.count("vendeu") == ESTOQUE_INICIAL
    assert resultados.count("recusada") == VENDAS_AO_MESMO_TEMPO - ESTOQUE_INICIAL
    with Session(engine_postgres) as sessao:
        assert sessao.get(Produto, produto_id).estoque_atual == 0
        assert estoque_pelas_movimentacoes(sessao, produto_id) == 0
