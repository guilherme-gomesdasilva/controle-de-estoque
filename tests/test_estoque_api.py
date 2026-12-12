"""Testes das rotas de estoque (/api/estoque e /api/estoque/alertas)."""

import pytest

from app.models import Produto, TipoMovimentacao
from app.services.movimentacoes import registrar_movimentacao

URL = "/api/estoque"
URL_ALERTAS = "/api/estoque/alertas"


@pytest.fixture
def novo_produto(sessao, maria):
    """Cadastra um produto e dá a ele o estoque pedido (por uma entrada, como na vida real)."""

    def criar(codigo, estoque, minimo, nome=None, categoria="Cabos", ativo=True) -> Produto:
        produto = Produto(
            nome=nome or f"Produto {codigo}", categoria=categoria, codigo_interno=codigo,
            custo_centavos=500, preco_venda_centavos=1000, estoque_minimo=minimo,
        )
        sessao.add(produto)
        sessao.commit()
        if estoque:
            registrar_movimentacao(sessao, maria, produto.id, TipoMovimentacao.ENTRADA, estoque)
        if not ativo:
            produto.ativo = False
            sessao.commit()
        return produto

    return criar


def codigos(resposta) -> list[str]:
    assert resposta.status_code == 200, resposta.json()
    return [item["codigo_interno"] for item in resposta.json()]


# --- Login obrigatório ---------------------------------------------------


@pytest.mark.parametrize("url", [URL, URL_ALERTAS])
def test_rotas_exigem_login(cliente, url):
    resposta = cliente.get(url)

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Faça login para continuar."}


# --- Estoque atual -------------------------------------------------------


def test_estoque_mostra_quantidade_minimo_e_quanto_falta(cliente_logado, novo_produto):
    cabo = novo_produto("CAB-001", estoque=2, minimo=5, nome="Cabo USB-C")

    resposta = cliente_logado.get(URL)

    assert resposta.json() == [
        {
            "id": cabo.id,
            "nome": "Cabo USB-C",
            "categoria": "Cabos",
            "codigo_interno": "CAB-001",
            "estoque_atual": 2,
            "estoque_minimo": 5,
            "abaixo_do_minimo": True,
            "falta_para_o_minimo": 3,
        }
    ]


def test_estoque_em_ordem_de_nome_e_sem_produtos_desativados(cliente_logado, novo_produto):
    novo_produto("B", estoque=1, minimo=0, nome="Bateria")
    novo_produto("A", estoque=1, minimo=0, nome="Adaptador")
    novo_produto("X", estoque=1, minimo=0, nome="Antigo", ativo=False)

    assert codigos(cliente_logado.get(URL)) == ["A", "B"]


def test_estoque_com_filtros_de_busca_e_categoria(cliente_logado, novo_produto):
    novo_produto("CAB-001", estoque=1, minimo=0, nome="Cabo USB-C", categoria="Cabos")
    novo_produto("CAR-001", estoque=1, minimo=0, nome="Carregador USB", categoria="Carregadores")

    assert codigos(cliente_logado.get(URL, params={"busca": "usb"})) == ["CAB-001", "CAR-001"]
    assert codigos(cliente_logado.get(URL, params={"categoria": "carregadores"})) == ["CAR-001"]


def test_estoque_recusa_filtro_invalido_em_portugues(cliente_logado):
    resposta = cliente_logado.get(URL, params={"busca": "x" * 121})

    assert resposta.status_code == 422
    assert "busca: deve ter no máximo 120 caracteres" in resposta.json()["detail"]


# --- Alertas -------------------------------------------------------------


def test_alerta_so_quando_o_estoque_fica_abaixo_do_minimo(cliente_logado, novo_produto):
    novo_produto("ABAIXO", estoque=4, minimo=5)
    novo_produto("IGUAL", estoque=5, minimo=5)  # igual ao mínimo: ainda não é alerta
    novo_produto("ACIMA", estoque=6, minimo=5)
    novo_produto("SEM-MINIMO", estoque=0, minimo=0)  # mínimo 0: nunca gera alerta

    assert codigos(cliente_logado.get(URL_ALERTAS)) == ["ABAIXO"]


def test_alerta_ignora_produtos_desativados(cliente_logado, novo_produto):
    novo_produto("DESATIVADO", estoque=0, minimo=5, ativo=False)

    assert codigos(cliente_logado.get(URL_ALERTAS)) == []


def test_alertas_mais_urgentes_primeiro(cliente_logado, novo_produto):
    novo_produto("FALTAM-2", estoque=3, minimo=5)
    novo_produto("FALTAM-8", estoque=2, minimo=10)
    novo_produto("ZERADO-B", estoque=0, minimo=1, nome="Bateria")
    novo_produto("ZERADO-A", estoque=0, minimo=1, nome="Adaptador")

    # Zerados primeiro (por nome, pois faltam o mesmo tanto), depois quem está mais longe do mínimo.
    assert codigos(cliente_logado.get(URL_ALERTAS)) == ["ZERADO-A", "ZERADO-B", "FALTAM-8", "FALTAM-2"]


def test_alerta_some_quando_o_estoque_e_reposto(cliente_logado, novo_produto):
    cabo = novo_produto("CAB-001", estoque=1, minimo=5)
    assert codigos(cliente_logado.get(URL_ALERTAS)) == ["CAB-001"]

    cliente_logado.post("/api/movimentacoes", json={"produto_id": cabo.id, "tipo": "entrada", "quantidade": 4})

    assert codigos(cliente_logado.get(URL_ALERTAS)) == []


def test_alerta_aparece_depois_de_uma_venda(cliente_logado, novo_produto):
    cabo = novo_produto("CAB-001", estoque=5, minimo=5)
    assert codigos(cliente_logado.get(URL_ALERTAS)) == []

    cliente_logado.post("/api/movimentacoes", json={"produto_id": cabo.id, "tipo": "saida", "quantidade": 1})

    resposta = cliente_logado.get(URL_ALERTAS)
    assert codigos(resposta) == ["CAB-001"]
    assert resposta.json()[0]["falta_para_o_minimo"] == 1


def test_alertas_empatados_em_tudo_saem_na_ordem_de_cadastro(cliente_logado, novo_produto):
    # Mesmo nome e mesma falta: o último desempate é o id (quem foi cadastrado antes).
    primeiro = novo_produto("ZZZ", estoque=1, minimo=3, nome="Película")
    segundo = novo_produto("AAA", estoque=1, minimo=3, nome="Película")

    resposta = cliente_logado.get(URL_ALERTAS)

    assert [item["id"] for item in resposta.json()] == [primeiro.id, segundo.id]
