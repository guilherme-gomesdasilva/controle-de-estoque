"""Testes da tabela de produtos (regras garantidas pelo próprio banco)."""

from datetime import UTC, datetime
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.models import Produto


def criar_produto(**alteracoes) -> Produto:
    """Produto válido de exemplo; os testes mudam só o campo que interessa."""
    dados = {
        "nome": "Cabo USB-C 1m",
        "categoria": "Cabos",
        "codigo_interno": "CAB-001",
        "ean": "7891234567895",
        "custo_centavos": 850,
        "preco_venda_centavos": 1990,
        "estoque_minimo": 5,
    }
    dados.update(alteracoes)
    return Produto(**dados)


def test_produto_novo_comeca_ativo_com_estoque_zero(sessao):
    produto = criar_produto()
    sessao.add(produto)
    sessao.commit()

    assert produto.id is not None
    assert produto.estoque_atual == 0
    assert produto.ativo is True
    assert produto.criado_em is not None
    assert produto.atualizado_em is not None


def test_atualizado_em_muda_quando_o_produto_e_alterado(sessao):
    # Começa com uma data antiga conhecida. (Comparar com "agora" poderia
    # falhar no Windows, onde o relógio às vezes repete o mesmo instante.)
    data_antiga = datetime(2020, 1, 1, tzinfo=UTC)
    produto = criar_produto(atualizado_em=data_antiga)
    sessao.add(produto)
    sessao.commit()

    produto.preco_venda_centavos = 2490
    sessao.commit()

    assert produto.atualizado_em > data_antiga


def test_nao_permite_codigo_interno_repetido(sessao):
    sessao.add(criar_produto(codigo_interno="CAB-001", ean=None))
    sessao.commit()

    sessao.add(criar_produto(codigo_interno="CAB-001", ean=None))
    with pytest.raises(IntegrityError):
        sessao.commit()


def test_nao_permite_ean_repetido(sessao):
    sessao.add(criar_produto(codigo_interno="CAB-001", ean="7891234567895"))
    sessao.commit()

    sessao.add(criar_produto(codigo_interno="CAB-002", ean="7891234567895"))
    with pytest.raises(IntegrityError):
        sessao.commit()


def test_permite_varios_produtos_sem_ean(sessao):
    sessao.add(criar_produto(codigo_interno="SRV-001", ean=None))
    sessao.add(criar_produto(codigo_interno="SRV-002", ean=None))
    sessao.commit()

    assert sessao.query(Produto).count() == 2


@pytest.mark.parametrize(
    "campo, regra",
    [
        ("custo_centavos", "custo_nao_negativo"),
        ("preco_venda_centavos", "preco_nao_negativo"),
        ("estoque_minimo", "estoque_minimo_nao_negativo"),
        ("estoque_atual", "estoque_atual_nao_negativo"),
    ],
)
def test_banco_recusa_valores_negativos(sessao, campo, regra):
    sessao.add(criar_produto(**{campo: -1}))

    # O nome da regra aparece no erro dos dois bancos (SQLite e PostgreSQL).
    with pytest.raises(IntegrityError, match=f"ck_produtos_{regra}"):
        sessao.commit()


@pytest.mark.parametrize(
    "campo",
    ["custo_centavos", "preco_venda_centavos", "estoque_minimo", "estoque_atual"],
)
@pytest.mark.parametrize("valor_nao_inteiro", [1.5, 2.0, Decimal("10.00"), "100", True])
def test_recusa_valores_que_nao_sao_numeros_inteiros(campo, valor_nao_inteiro):
    # Sem esta regra, o SQLite gravaria 1.5 numa coluna de inteiros.
    with pytest.raises(TypeError, match=f"{campo} deve ser um número inteiro"):
        criar_produto(**{campo: valor_nao_inteiro})
