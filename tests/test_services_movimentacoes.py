"""Testes das regras de movimentação (app/services/movimentacoes.py)."""

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import criar_engine
from app.models import Base, MotivoPerda, Movimentacao, Produto, TipoMovimentacao, Usuario
from app.services.movimentacoes import (
    EstoqueInsuficiente,
    MovimentacaoInvalida,
    ProdutoDesativado,
    estoque_pelas_movimentacoes,
    registrar_movimentacao,
)
from app.services.produtos import ProdutoNaoEncontrado
from app.services.usuarios import criar_usuario

ENTRADA = TipoMovimentacao.ENTRADA
SAIDA = TipoMovimentacao.SAIDA
PERDA = TipoMovimentacao.PERDA
AJUSTE = TipoMovimentacao.AJUSTE


def novo_produto(sessao, codigo="CAB-001", nome="Cabo USB-C") -> Produto:
    produto = Produto(
        nome=nome, categoria="Cabos", codigo_interno=codigo,
        custo_centavos=850, preco_venda_centavos=1990, estoque_minimo=2,
    )
    sessao.add(produto)
    sessao.commit()
    return produto


@pytest.fixture
def produto(sessao) -> Produto:
    return novo_produto(sessao)


@pytest.fixture
def registrar(sessao, maria, produto):
    """Atalho: registra uma movimentação do produto, feita pela maria."""
    def _registrar(tipo, quantidade, **outros) -> Movimentacao:
        outros.setdefault("produto_id", produto.id)
        return registrar_movimentacao(sessao, maria, tipo=tipo, quantidade=quantidade, **outros)
    return _registrar


def contar_movimentacoes(sessao) -> int:
    return sessao.query(Movimentacao).count()


# --- Entrada, saída e perda ----------------------------------------------


def test_entrada_aumenta_o_estoque_e_guarda_os_detalhes(sessao, registrar, produto, maria):
    movimentacao = registrar(ENTRADA, 10)

    assert produto.estoque_atual == 10
    assert movimentacao.quantidade == 10
    assert movimentacao.estoque_apos == 10
    assert movimentacao.usuario_id == maria.id
    assert movimentacao.criado_em is not None
    assert movimentacao.custo_unitario_centavos == 850
    assert movimentacao.preco_unitario_centavos == 1990


def test_saida_diminui_o_estoque_e_grava_quantidade_negativa(registrar, produto):
    registrar(ENTRADA, 10)

    saida = registrar(SAIDA, 3)

    assert saida.quantidade == -3
    assert saida.estoque_apos == 7
    assert produto.estoque_atual == 7


def test_perda_diminui_o_estoque_e_guarda_o_motivo(registrar, produto):
    registrar(ENTRADA, 5)

    perda = registrar(PERDA, 1, motivo_perda=MotivoPerda.QUEBRA)

    assert perda.quantidade == -1
    assert perda.motivo_perda == MotivoPerda.QUEBRA
    assert produto.estoque_atual == 4


def test_saida_pode_zerar_o_estoque(registrar, produto):
    registrar(ENTRADA, 3)

    registrar(SAIDA, 3)

    assert produto.estoque_atual == 0


def test_preco_copiado_e_o_da_epoca(sessao, registrar, produto):
    primeira = registrar(ENTRADA, 5)
    produto.preco_venda_centavos = 2490
    sessao.commit()

    segunda = registrar(SAIDA, 1)

    assert primeira.preco_unitario_centavos == 1990  # não muda depois
    assert segunda.preco_unitario_centavos == 2490


# --- Estoque nunca negativo ----------------------------------------------


def test_saida_maior_que_o_estoque_e_bloqueada_com_mensagem_clara(sessao, registrar, produto):
    registrar(ENTRADA, 3)

    with pytest.raises(EstoqueInsuficiente) as erro:
        registrar(SAIDA, 5)

    assert str(erro.value) == (
        "Estoque insuficiente: o produto 'Cabo USB-C' tem 3 unidade(s) e você tentou retirar 5."
    )
    assert produto.estoque_atual == 3
    assert contar_movimentacoes(sessao) == 1  # só a entrada


@pytest.mark.parametrize(
    "tipo, quantidade, outros",
    [
        (SAIDA, 1, {}),
        (PERDA, 1, {"motivo_perda": MotivoPerda.FURTO}),
        (AJUSTE, -1, {"observacao": "Contagem"}),
    ],
)
def test_nada_sai_de_estoque_zerado(sessao, registrar, produto, tipo, quantidade, outros):
    with pytest.raises(EstoqueInsuficiente, match="tem 0 unidade"):
        registrar(tipo, quantidade, **outros)

    assert produto.estoque_atual == 0
    assert contar_movimentacoes(sessao) == 0


@pytest.fixture
def dois_caixas(tmp_path):
    """Banco em arquivo com um produto (5 unidades) e duas sessões separadas.

    Cada sessão é como um caixa com a tela aberta: o produto fica carregado na
    memória dela e pode estar desatualizado quando o outro caixa mexer nele.
    Devolve (caixa_1, caixa_2, produto_no_caixa_1, produto_no_caixa_2, usuario_id).
    """
    engine = criar_engine(f"sqlite:///{tmp_path / 'caixas.db'}")
    Base.metadata.create_all(engine)
    with Session(engine) as preparo:
        vendedor = criar_usuario(preparo, "joao", "João", "senha-do-joao")
        vendedor_id = vendedor.id  # guarda o id enquanto a sessão está aberta
        produto_id = novo_produto(preparo).id
        registrar_movimentacao(preparo, vendedor, produto_id, ENTRADA, 5)

    with Session(engine) as caixa_1, Session(engine) as caixa_2:
        # Guardar em variáveis evita que o Python descarte os objetos da memória.
        produto_no_caixa_1 = caixa_1.get(Produto, produto_id)
        produto_no_caixa_2 = caixa_2.get(Produto, produto_id)
        assert produto_no_caixa_1.estoque_atual == produto_no_caixa_2.estoque_atual == 5
        yield caixa_1, caixa_2, produto_no_caixa_1, produto_no_caixa_2, vendedor_id
    engine.dispose()


def test_caixa_com_estoque_desatualizado_na_tela_nao_vende_o_que_ja_saiu(dois_caixas):
    caixa_1, caixa_2, produto_1, produto_2, usuario_id = dois_caixas

    # Caixa 2 vende as 5 unidades.
    registrar_movimentacao(caixa_2, caixa_2.get(Usuario, usuario_id), produto_2.id, SAIDA, 5)

    # Caixa 1 ainda "acha" que há 5, mas o banco confere o valor real.
    assert produto_1.estoque_atual == 5
    with pytest.raises(EstoqueInsuficiente, match="tem 0 unidade"):
        registrar_movimentacao(caixa_1, caixa_1.get(Usuario, usuario_id), produto_1.id, SAIDA, 5)

    assert estoque_pelas_movimentacoes(caixa_1, produto_1.id) == 0


def test_produto_desativado_por_outra_pessoa_nao_recebe_movimentacao(dois_caixas):
    caixa_1, caixa_2, produto_1, produto_2, usuario_id = dois_caixas

    produto_2.ativo = False  # caixa 2 desativa o produto
    caixa_2.commit()

    assert produto_1.ativo is True  # na tela do caixa 1, ainda aparece ativo
    with pytest.raises(ProdutoDesativado, match="está desativado"):
        registrar_movimentacao(caixa_1, caixa_1.get(Usuario, usuario_id), produto_1.id, SAIDA, 1)


def test_preco_copiado_e_o_mais_recente_do_banco(dois_caixas):
    caixa_1, caixa_2, produto_1, produto_2, usuario_id = dois_caixas

    produto_2.preco_venda_centavos = 2490  # caixa 2 muda o preço
    produto_2.custo_centavos = 1000
    caixa_2.commit()

    assert produto_1.preco_venda_centavos == 1990  # na tela do caixa 1, preço antigo
    saida = registrar_movimentacao(caixa_1, caixa_1.get(Usuario, usuario_id), produto_1.id, SAIDA, 1)

    assert saida.preco_unitario_centavos == 2490
    assert saida.custo_unitario_centavos == 1000


# --- Ajuste --------------------------------------------------------------


def test_ajuste_pode_aumentar_ou_diminuir(registrar, produto):
    registrar(ENTRADA, 10)

    registrar(AJUSTE, -4, observacao="Contagem física deu 6")
    assert produto.estoque_atual == 6

    registrar(AJUSTE, 2, observacao="Achadas 2 no depósito")
    assert produto.estoque_atual == 8


def test_ajuste_corrige_uma_movimentacao_errada(registrar, produto):
    errada = registrar(ENTRADA, 10)

    ajuste = registrar(AJUSTE, -5, observacao="Eram 5, não 10", movimentacao_corrigida_id=errada.id)

    assert ajuste.movimentacao_corrigida_id == errada.id
    assert produto.estoque_atual == 5


def test_ajuste_nao_pode_corrigir_movimentacao_de_outro_produto(sessao, registrar):
    outro = novo_produto(sessao, codigo="CAR-020", nome="Carregador 20W")
    do_outro = registrar(ENTRADA, 2, produto_id=outro.id)

    with pytest.raises(MovimentacaoInvalida, match="é de outro produto, não de 'Cabo USB-C'"):
        registrar(AJUSTE, 1, observacao="x", movimentacao_corrigida_id=do_outro.id)


def test_ajuste_nao_pode_corrigir_movimentacao_inexistente(registrar):
    with pytest.raises(MovimentacaoInvalida, match="A movimentação a corrigir não foi encontrada."):
        registrar(AJUSTE, 1, observacao="x", movimentacao_corrigida_id=9999)


def test_so_ajuste_pode_corrigir(registrar):
    entrada = registrar(ENTRADA, 2)

    with pytest.raises(MovimentacaoInvalida, match="Só um ajuste pode corrigir"):
        registrar(ENTRADA, 1, movimentacao_corrigida_id=entrada.id)


# --- Regras de quantidade, motivo e observação ----------------------------


@pytest.mark.parametrize(
    "tipo, quantidade, outros, mensagem",
    [
        (ENTRADA, 0, {}, "A quantidade deve ser maior que zero."),
        (SAIDA, -3, {}, "A quantidade deve ser maior que zero."),
        (ENTRADA, 2.5, {}, "A quantidade deve ser um número inteiro."),
        (ENTRADA, True, {}, "A quantidade deve ser um número inteiro."),
        (ENTRADA, 1_000_001, {}, "A quantidade pode ser no máximo 1000000."),
        (AJUSTE, 0, {"observacao": "x"}, "Zero não muda nada."),
        (PERDA, 1, {}, "Informe o motivo da perda"),
        (ENTRADA, 1, {"motivo_perda": MotivoPerda.DEFEITO}, "O motivo só é usado em perdas."),
        (PERDA, 1, {"motivo_perda": MotivoPerda.OUTRO}, "explique o que aconteceu na observação"),
        (AJUSTE, 1, {}, "No ajuste, explique na observação"),
        # Observação só com espaços, tabulação ou quebra de linha conta como vazia.
        (AJUSTE, 1, {"observacao": " \t\n "}, "No ajuste, explique na observação"),
        (AJUSTE, 1, {"observacao": "x" * 501}, "no máximo 500 caracteres"),
    ],
)
def test_recusa_movimentacoes_fora_das_regras(sessao, registrar, produto, tipo, quantidade, outros, mensagem):
    registrar(ENTRADA, 5)

    with pytest.raises(MovimentacaoInvalida, match=mensagem):
        registrar(tipo, quantidade, **outros)

    assert produto.estoque_atual == 5
    assert contar_movimentacoes(sessao) == 1


def test_observacao_e_gravada_sem_espacos_nas_pontas(registrar):
    registrar(ENTRADA, 5)

    ajuste = registrar(AJUSTE, 1, observacao="  Contagem do mês \n")

    assert ajuste.observacao == "Contagem do mês"


# --- Produto -------------------------------------------------------------


def test_produto_inexistente(registrar):
    with pytest.raises(ProdutoNaoEncontrado, match="Produto não encontrado."):
        registrar(ENTRADA, 1, produto_id=9999)


def test_produto_desativado_nao_recebe_movimentacoes(sessao, registrar, produto):
    produto.ativo = False
    sessao.commit()

    with pytest.raises(ProdutoDesativado, match="O produto 'Cabo USB-C' está desativado"):
        registrar(ENTRADA, 1)


# --- O estoque sempre bate com o histórico -------------------------------


def test_estoque_atual_e_sempre_a_soma_das_movimentacoes(sessao, registrar, produto):
    registrar(ENTRADA, 20)
    registrar(SAIDA, 7)
    registrar(PERDA, 2, motivo_perda=MotivoPerda.DEFEITO)
    with pytest.raises(EstoqueInsuficiente):
        registrar(SAIDA, 50)  # recusada: não pode entrar na conta
    registrar(AJUSTE, -1, observacao="Contagem")
    registrar(ENTRADA, 4)

    sessao.expire_all()  # lê de novo do banco
    assert produto.estoque_atual == 14
    assert estoque_pelas_movimentacoes(sessao, produto.id) == 14
    saldos = [m.estoque_apos for m in sessao.query(Movimentacao).order_by(Movimentacao.id)]
    assert saldos == [20, 13, 11, 10, 14]


# --- Tipo e motivo inválidos ---------------------------------------------


def test_recusa_tipo_desconhecido(sessao, registrar):
    with pytest.raises(MovimentacaoInvalida, match="Tipo inválido: use entrada, saida, perda ou ajuste."):
        registrar("doacao", 1)

    assert contar_movimentacoes(sessao) == 0


def test_recusa_motivo_desconhecido(sessao, registrar):
    registrar(ENTRADA, 2)

    with pytest.raises(MovimentacaoInvalida, match="Motivo inválido"):
        registrar(PERDA, 1, motivo_perda="roubo")


def test_aceita_tipo_e_motivo_como_texto(registrar, produto):
    # A rota vai receber "perda" e "quebra" como texto, vindos do JSON.
    registrar("entrada", 3)
    perda = registrar("perda", 1, motivo_perda="quebra")

    assert perda.tipo == PERDA
    assert perda.motivo_perda == MotivoPerda.QUEBRA
    assert produto.estoque_atual == 2


# --- Falha ao gravar depois de mexer no estoque --------------------------


def test_falha_ao_gravar_a_movimentacao_desfaz_a_mudanca_no_estoque(sessao, registrar, produto, maria):
    registrar(ENTRADA, 5)
    # Um usuário que não existe no banco: o estoque é atualizado, mas a
    # gravação da movimentação falha (chave estrangeira).
    usuario_fantasma = Usuario(id=9999, nome_usuario="fantasma", nome="Fantasma", senha_hash="x")

    with pytest.raises(IntegrityError):
        registrar_movimentacao(sessao, usuario_fantasma, produto.id, SAIDA, 2)

    sessao.expire_all()
    assert produto.estoque_atual == 5  # a saída de 2 foi desfeita
    assert estoque_pelas_movimentacoes(sessao, produto.id) == 5
    # A sessão continua utilizável.
    registrar(SAIDA, 1)
    assert produto.estoque_atual == 4
