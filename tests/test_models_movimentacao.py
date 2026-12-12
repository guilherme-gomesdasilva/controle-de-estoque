"""Testes da tabela de movimentações (regras garantidas pelo banco e pelo model)."""

import pytest
from sqlalchemy import delete, text, update
from sqlalchemy.exc import IntegrityError, StatementError

from app.models import (
    MotivoPerda,
    Movimentacao,
    MovimentacaoImutavel,
    Produto,
    TipoMovimentacao,
    Usuario,
)

# O SQLite e o PostgreSQL escrevem este erro de jeitos diferentes.
ERRO_DE_CHAVE_ESTRANGEIRA = "FOREIGN KEY constraint failed|violates foreign key constraint"


@pytest.fixture
def produto(sessao) -> Produto:
    produto = Produto(
        nome="Cabo USB-C 1m", categoria="Cabos", codigo_interno="CAB-001",
        custo_centavos=850, preco_venda_centavos=1990,
    )
    sessao.add(produto)
    sessao.commit()
    return produto


@pytest.fixture
def usuario(sessao) -> Usuario:
    usuario = Usuario(nome_usuario="maria", nome="Maria Silva", senha_hash="hash-qualquer")
    sessao.add(usuario)
    sessao.commit()
    return usuario


@pytest.fixture
def nova_movimentacao(produto, usuario):
    """Fábrica de movimentações válidas (entrada de 10); cada teste muda o que interessa."""
    def criar(**alteracoes) -> Movimentacao:
        dados = {
            "produto_id": produto.id,
            "usuario_id": usuario.id,
            "tipo": TipoMovimentacao.ENTRADA,
            "quantidade": 10,
            "custo_unitario_centavos": 850,
            "preco_unitario_centavos": 1990,
            "estoque_apos": 10,
        }
        dados.update(alteracoes)
        return Movimentacao(**dados)
    return criar


def gravar(sessao, movimentacao: Movimentacao) -> Movimentacao:
    sessao.add(movimentacao)
    sessao.commit()
    return movimentacao


def gravar_deve_falhar(sessao, movimentacao: Movimentacao, regra: str) -> None:
    """Confere que o banco recusa a movimentação exatamente pela regra (CHECK) indicada.

    O SQLite cita o nome da regra na mensagem de erro; conferir o nome prova
    que a recusa foi pelo motivo esperado, e não por outra regra qualquer.
    """
    sessao.add(movimentacao)
    # O nome da regra aparece no erro dos dois bancos (SQLite e PostgreSQL).
    with pytest.raises(IntegrityError, match=f"ck_movimentacoes_{regra}"):
        sessao.commit()
    sessao.rollback()


# --- Casos válidos -------------------------------------------------------


def test_grava_entrada_com_quem_fez_e_quando(sessao, nova_movimentacao, usuario, produto):
    movimentacao = gravar(sessao, nova_movimentacao())

    assert movimentacao.id is not None
    assert movimentacao.criado_em is not None
    assert movimentacao.usuario.nome == "Maria Silva"
    assert movimentacao.produto.nome == "Cabo USB-C 1m"


def test_tipo_e_motivo_sao_gravados_como_texto_legivel(sessao, nova_movimentacao):
    gravar(sessao, nova_movimentacao(
        tipo=TipoMovimentacao.PERDA, quantidade=-1, motivo_perda=MotivoPerda.QUEBRA, estoque_apos=9,
    ))

    linha = sessao.execute(text("SELECT tipo, motivo_perda FROM movimentacoes")).one()
    assert tuple(linha) == ("perda", "quebra")


@pytest.mark.parametrize(
    "alteracoes",
    [
        {"tipo": TipoMovimentacao.SAIDA, "quantidade": -2},
        {"tipo": TipoMovimentacao.PERDA, "quantidade": -1, "motivo_perda": MotivoPerda.FURTO},
        {"tipo": TipoMovimentacao.PERDA, "quantidade": -1, "motivo_perda": MotivoPerda.OUTRO,
         "observacao": "Caiu na pia"},
        {"tipo": TipoMovimentacao.AJUSTE, "quantidade": 3, "observacao": "Contagem do mês"},
        {"tipo": TipoMovimentacao.AJUSTE, "quantidade": -3, "observacao": "Entrada lançada a mais"},
    ],
)
def test_aceita_movimentacoes_validas(sessao, nova_movimentacao, alteracoes):
    gravar(sessao, nova_movimentacao(**alteracoes))

    assert sessao.query(Movimentacao).count() == 1


def test_ajuste_pode_apontar_a_movimentacao_que_corrige(sessao, nova_movimentacao):
    errada = gravar(sessao, nova_movimentacao(quantidade=10))

    ajuste = gravar(sessao, nova_movimentacao(
        tipo=TipoMovimentacao.AJUSTE, quantidade=-5, observacao="Eram 5, não 10",
        movimentacao_corrigida_id=errada.id, estoque_apos=5,
    ))

    assert ajuste.movimentacao_corrigida_id == errada.id


# --- Regras do banco (CHECK) ---------------------------------------------


@pytest.mark.parametrize(
    "alteracoes",
    [
        {"tipo": TipoMovimentacao.ENTRADA, "quantidade": -5},  # entrada negativa
        {"tipo": TipoMovimentacao.SAIDA, "quantidade": 5},  # saída positiva
        {"tipo": TipoMovimentacao.PERDA, "quantidade": 5, "motivo_perda": MotivoPerda.QUEBRA},
        {"tipo": TipoMovimentacao.AJUSTE, "quantidade": 0, "observacao": "Nada"},  # ajuste zero
        {"tipo": TipoMovimentacao.ENTRADA, "quantidade": 0},
    ],
)
def test_sinal_da_quantidade_combina_com_o_tipo(sessao, nova_movimentacao, alteracoes):
    gravar_deve_falhar(sessao, nova_movimentacao(**alteracoes), "sinal_da_quantidade")


def test_perda_sem_motivo_e_recusada(sessao, nova_movimentacao):
    movimentacao = nova_movimentacao(tipo=TipoMovimentacao.PERDA, quantidade=-1)
    gravar_deve_falhar(sessao, movimentacao, "motivo_so_em_perda")


def test_motivo_de_perda_em_outro_tipo_e_recusado(sessao, nova_movimentacao):
    movimentacao = nova_movimentacao(motivo_perda=MotivoPerda.DEFEITO)  # entrada
    gravar_deve_falhar(sessao, movimentacao, "motivo_so_em_perda")


def test_ajuste_sem_observacao_e_recusado(sessao, nova_movimentacao):
    movimentacao = nova_movimentacao(tipo=TipoMovimentacao.AJUSTE, quantidade=1)
    gravar_deve_falhar(sessao, movimentacao, "observacao_obrigatoria")


def test_perda_por_outro_motivo_sem_observacao_e_recusada(sessao, nova_movimentacao):
    movimentacao = nova_movimentacao(
        tipo=TipoMovimentacao.PERDA, quantidade=-1, motivo_perda=MotivoPerda.OUTRO
    )
    gravar_deve_falhar(sessao, movimentacao, "observacao_obrigatoria")


def test_observacao_so_com_espacos_e_recusada(sessao, nova_movimentacao):
    movimentacao = nova_movimentacao(tipo=TipoMovimentacao.AJUSTE, quantidade=1, observacao="   ")
    gravar_deve_falhar(sessao, movimentacao, "observacao_nao_vazia")


def test_so_ajuste_pode_apontar_movimentacao_corrigida(sessao, nova_movimentacao):
    anterior = gravar(sessao, nova_movimentacao())
    movimentacao = nova_movimentacao(movimentacao_corrigida_id=anterior.id)  # entrada
    gravar_deve_falhar(sessao, movimentacao, "correcao_so_em_ajuste")


@pytest.mark.parametrize(
    "campo, regra",
    [
        ("custo_unitario_centavos", "custo_nao_negativo"),
        ("preco_unitario_centavos", "preco_nao_negativo"),
        ("estoque_apos", "estoque_apos_nao_negativo"),
    ],
)
def test_valores_negativos_sao_recusados(sessao, nova_movimentacao, campo, regra):
    gravar_deve_falhar(sessao, nova_movimentacao(**{campo: -1}), regra)


def test_tipo_desconhecido_e_recusado(nova_movimentacao, sessao):
    sessao.add(nova_movimentacao(tipo="doacao"))

    with pytest.raises(StatementError):
        sessao.commit()


def test_produto_inexistente_e_recusado(sessao, nova_movimentacao):
    sessao.add(nova_movimentacao(produto_id=9999))

    with pytest.raises(IntegrityError, match=ERRO_DE_CHAVE_ESTRANGEIRA):
        sessao.commit()


@pytest.mark.parametrize(
    "campo", ["quantidade", "custo_unitario_centavos", "preco_unitario_centavos", "estoque_apos"]
)
def test_recusa_valores_que_nao_sao_numeros_inteiros(nova_movimentacao, campo):
    with pytest.raises(TypeError, match=f"{campo} deve ser um número inteiro"):
        nova_movimentacao(**{campo: 1.5})


# --- Movimentações nunca mudam -------------------------------------------


def test_movimentacao_gravada_nao_pode_ser_alterada(sessao, nova_movimentacao):
    movimentacao = gravar(sessao, nova_movimentacao())

    movimentacao.observacao = "tentando mudar"
    with pytest.raises(MovimentacaoImutavel, match="não pode ser alterada. Para corrigir, registre um ajuste"):
        sessao.commit()


def test_movimentacao_gravada_nao_pode_ser_apagada(sessao, nova_movimentacao):
    movimentacao = gravar(sessao, nova_movimentacao())

    sessao.delete(movimentacao)
    with pytest.raises(MovimentacaoImutavel, match="não pode ser apagada"):
        sessao.commit()


def test_produto_com_movimentacoes_nao_pode_ser_apagado(sessao, nova_movimentacao, produto):
    gravar(sessao, nova_movimentacao())

    # Apaga direto no banco (sem passar pelo model) para testar a regra do banco.
    with pytest.raises(IntegrityError, match=ERRO_DE_CHAVE_ESTRANGEIRA):
        sessao.execute(text("DELETE FROM produtos WHERE id = :id"), {"id": produto.id})
        sessao.commit()



# O banco também barra, por triggers, o que não passa pelos objetos do model.


def test_banco_barra_alteracao_em_massa(sessao, nova_movimentacao):
    gravar(sessao, nova_movimentacao())

    with pytest.raises(IntegrityError, match="Movimentações não podem ser alteradas"):
        sessao.execute(update(Movimentacao).values(quantidade=999))


def test_banco_barra_exclusao_por_sql_direto(sessao, nova_movimentacao):
    gravar(sessao, nova_movimentacao())

    with pytest.raises(IntegrityError, match="Movimentações não podem ser apagadas"):
        sessao.execute(text("DELETE FROM movimentacoes"))


def test_banco_barra_exclusao_em_massa(sessao, nova_movimentacao):
    gravar(sessao, nova_movimentacao())

    with pytest.raises(IntegrityError, match="Movimentações não podem ser apagadas"):
        sessao.execute(delete(Movimentacao))
