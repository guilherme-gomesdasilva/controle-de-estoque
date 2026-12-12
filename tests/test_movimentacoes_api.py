"""Testes das rotas de movimentações (/api/movimentacoes)."""

from datetime import UTC, datetime

import pytest

from app.models import MotivoPerda, Movimentacao, Produto, TipoMovimentacao

URL = "/api/movimentacoes"


def novo_produto(sessao, codigo="CAB-001", nome="Cabo USB-C", ativo=True) -> Produto:
    produto = Produto(
        nome=nome, categoria="Cabos", codigo_interno=codigo,
        custo_centavos=850, preco_venda_centavos=1990, ativo=ativo,
    )
    sessao.add(produto)
    sessao.commit()
    return produto


@pytest.fixture
def produto(sessao) -> Produto:
    return novo_produto(sessao)


def registrar(cliente, produto_id, tipo, quantidade, **outros):
    return cliente.post(URL, json={"produto_id": produto_id, "tipo": tipo, "quantidade": quantidade, **outros})


# --- Login obrigatório ---------------------------------------------------


@pytest.mark.parametrize("metodo", ["get", "post"])
def test_rotas_exigem_login(cliente, metodo):
    resposta = getattr(cliente, metodo)(URL)

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Faça login para continuar."}


# --- Registrar -----------------------------------------------------------


def test_registra_entrada_com_quem_fez(cliente_logado, produto, maria):
    resposta = registrar(cliente_logado, produto.id, "entrada", 10)

    assert resposta.status_code == 201
    corpo = resposta.json()
    assert corpo["tipo"] == "entrada"
    assert corpo["quantidade"] == 10
    assert corpo["estoque_apos"] == 10
    assert corpo["produto"] == {"id": produto.id, "nome": "Cabo USB-C", "codigo_interno": "CAB-001"}
    assert corpo["usuario"] == {"id": maria.id, "nome": "Maria Silva"}
    assert corpo["preco_unitario_centavos"] == 1990
    assert corpo["criado_em"].endswith("Z") or corpo["criado_em"].endswith("+00:00")


def test_registra_perda_com_motivo(cliente_logado, produto):
    registrar(cliente_logado, produto.id, "entrada", 5)

    resposta = registrar(cliente_logado, produto.id, "perda", 1, motivo_perda="quebra")

    assert resposta.status_code == 201
    assert resposta.json()["quantidade"] == -1
    assert resposta.json()["motivo_perda"] == "quebra"


def test_estoque_insuficiente_responde_409_com_mensagem_clara(cliente_logado, produto):
    registrar(cliente_logado, produto.id, "entrada", 3)

    resposta = registrar(cliente_logado, produto.id, "saida", 5)

    assert resposta.status_code == 409
    assert resposta.json() == {
        "detail": "Estoque insuficiente: o produto 'Cabo USB-C' tem 3 unidade(s) e você tentou retirar 5."
    }


def test_produto_desativado_responde_409(cliente_logado, sessao):
    desativado = novo_produto(sessao, ativo=False)

    resposta = registrar(cliente_logado, desativado.id, "entrada", 1)

    assert resposta.status_code == 409
    assert "está desativado" in resposta.json()["detail"]


def test_produto_inexistente_responde_404(cliente_logado):
    resposta = registrar(cliente_logado, 9999, "entrada", 1)

    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Produto não encontrado."}


@pytest.mark.parametrize(
    "tipo, quantidade, outros, mensagem",
    [
        ("perda", 1, {}, "Informe o motivo da perda: defeito, quebra, furto, vencimento ou outro."),
        ("ajuste", 1, {}, "No ajuste, explique na observação o motivo da correção."),
        ("entrada", 0, {}, "A quantidade deve ser maior que zero."),
    ],
)
def test_regras_do_servico_respondem_422_em_portugues(cliente_logado, produto, tipo, quantidade, outros, mensagem):
    resposta = registrar(cliente_logado, produto.id, tipo, quantidade, **outros)

    assert resposta.status_code == 422
    assert resposta.json() == {"detail": mensagem}


@pytest.mark.parametrize(
    "campo, valor, mensagem",
    [
        ("tipo", "doacao", "tipo: use um destes valores: 'entrada', 'saida', 'perda' ou 'ajuste'"),
        ("motivo_perda", "roubo", "motivo_perda: use um destes valores:"),
        ("quantidade", "5", "quantidade: deve ser um número inteiro"),
        ("quantidade", 2.5, "quantidade: deve ser um número inteiro"),
        ("observacao", "x" * 501, "observacao: deve ter no máximo 500 caracteres"),
        ("observacao", "Caiu\x00", "observacao: contém um caractere inválido"),
        ("observacao", "Caiu\x0b", "observacao: contém um caractere inválido"),
        ("produto_id", 2**31, "produto_id: deve ser menor ou igual a 2147483647"),
        ("movimentacao_corrigida_id", 2**31, "movimentacao_corrigida_id: deve ser menor ou igual a 2147483647"),
        # Quem fez e quando são definidos pelo servidor, nunca pela tela.
        ("usuario_id", 1, "usuario_id: campo não permitido"),
        ("criado_em", "2020-01-01T00:00:00Z", "criado_em: campo não permitido"),
    ],
)
def test_dados_em_formato_errado_respondem_422_em_portugues(cliente_logado, produto, campo, valor, mensagem):
    dados = {"produto_id": produto.id, "tipo": "entrada", "quantidade": 1, campo: valor}

    resposta = cliente_logado.post(URL, json=dados)

    assert resposta.status_code == 422
    assert mensagem in resposta.json()["detail"]


# --- Histórico -----------------------------------------------------------


def gravar_no_historico(sessao, produto, maria, criado_em, tipo=TipoMovimentacao.ENTRADA, quantidade=1):
    """Grava uma movimentação com data escolhida (só para testar os filtros).

    O serviço sempre usa a hora atual; aqui gravamos direto para controlar a data.
    """
    movimentacao = Movimentacao(
        produto_id=produto.id, usuario_id=maria.id, tipo=tipo, quantidade=quantidade,
        motivo_perda=MotivoPerda.DEFEITO if tipo == TipoMovimentacao.PERDA else None,
        custo_unitario_centavos=850, preco_unitario_centavos=1990, estoque_apos=0,
        criado_em=criado_em,
    )
    sessao.add(movimentacao)
    sessao.commit()
    return movimentacao


def ids(resposta) -> list[int]:
    assert resposta.status_code == 200, resposta.json()
    return [item["id"] for item in resposta.json()["itens"]]


def utc(*partes) -> datetime:
    return datetime(*partes, tzinfo=UTC)


def test_historico_vem_do_mais_recente_para_o_mais_antigo(cliente_logado, sessao, produto, maria):
    antiga = gravar_no_historico(sessao, produto, maria, utc(2026, 3, 1, 12))
    recente = gravar_no_historico(sessao, produto, maria, utc(2026, 3, 5, 12))

    resposta = cliente_logado.get(URL)

    assert ids(resposta) == [recente.id, antiga.id]
    assert resposta.json()["total"] == 2
    assert resposta.json()["itens"][0]["usuario"]["nome"] == "Maria Silva"


def test_filtro_por_dia_usa_o_horario_de_brasilia(cliente_logado, sessao, produto, maria):
    # Brasília = UTC-3. O dia 10/03 em Brasília vai de 10/03 03:00 UTC a 11/03 03:00 UTC.
    dia_9_tarde_da_noite = gravar_no_historico(sessao, produto, maria, utc(2026, 3, 10, 2, 59))  # 09/03 23:59
    dia_10_meia_noite = gravar_no_historico(sessao, produto, maria, utc(2026, 3, 10, 3, 0))  # 10/03 00:00
    dia_10_tarde_da_noite = gravar_no_historico(sessao, produto, maria, utc(2026, 3, 11, 2, 59))  # 10/03 23:59
    dia_11_meia_noite = gravar_no_historico(sessao, produto, maria, utc(2026, 3, 11, 3, 0))  # 11/03 00:00

    resposta = cliente_logado.get(URL, params={"data_inicio": "2026-03-10", "data_fim": "2026-03-10"})

    assert ids(resposta) == [dia_10_tarde_da_noite.id, dia_10_meia_noite.id]
    assert dia_9_tarde_da_noite.id not in ids(resposta)
    assert dia_11_meia_noite.id not in ids(resposta)


def test_filtro_so_com_data_inicial_ou_so_com_data_final(cliente_logado, sessao, produto, maria):
    marco = gravar_no_historico(sessao, produto, maria, utc(2026, 3, 15, 12))
    abril = gravar_no_historico(sessao, produto, maria, utc(2026, 4, 15, 12))

    assert ids(cliente_logado.get(URL, params={"data_inicio": "2026-04-01"})) == [abril.id]
    assert ids(cliente_logado.get(URL, params={"data_fim": "2026-03-31"})) == [marco.id]


def test_filtro_por_produto_e_por_tipo(cliente_logado, sessao, produto, maria):
    outro = novo_produto(sessao, codigo="CAR-020", nome="Carregador")
    entrada_cabo = gravar_no_historico(sessao, produto, maria, utc(2026, 3, 1, 12))
    perda_cabo = gravar_no_historico(
        sessao, produto, maria, utc(2026, 3, 2, 12), tipo=TipoMovimentacao.PERDA, quantidade=-1
    )
    entrada_carregador = gravar_no_historico(sessao, outro, maria, utc(2026, 3, 3, 12))

    assert ids(cliente_logado.get(URL, params={"produto_id": produto.id})) == [perda_cabo.id, entrada_cabo.id]
    assert ids(cliente_logado.get(URL, params={"tipo": "entrada"})) == [entrada_carregador.id, entrada_cabo.id]
    assert ids(cliente_logado.get(URL, params={"produto_id": produto.id, "tipo": "perda"})) == [perda_cabo.id]


def test_paginacao(cliente_logado, sessao, produto, maria):
    criadas = [gravar_no_historico(sessao, produto, maria, utc(2026, 3, dia, 12)) for dia in range(1, 6)]
    mais_recentes_primeiro = [m.id for m in reversed(criadas)]

    pagina_1 = cliente_logado.get(URL, params={"por_pagina": 2, "pagina": 1})
    pagina_3 = cliente_logado.get(URL, params={"por_pagina": 2, "pagina": 3})

    assert ids(pagina_1) == mais_recentes_primeiro[:2]
    assert ids(pagina_3) == mais_recentes_primeiro[4:]
    assert pagina_1.json()["total"] == 5
    assert pagina_1.json()["pagina"] == 1
    assert pagina_1.json()["por_pagina"] == 2


@pytest.mark.parametrize(
    "parametros, mensagem",
    [
        ({"data_inicio": "2026-03-10", "data_fim": "2026-03-01"},
         "A data final não pode ser anterior à data inicial."),
        ({"data_inicio": "10/03/2026"}, "data_inicio: deve ser uma data válida no formato AAAA-MM-DD"),
        # Formatos que o Pydantic aceitaria sozinho, aplicando um filtro sem avisar:
        ({"data_inicio": "0"}, "data_inicio: deve ser uma data válida no formato AAAA-MM-DD"),
        ({"data_inicio": "2026-03-10T00:00:00"}, "data_inicio: deve ser uma data válida"),
        ({"data_fim": "2026-02-30"}, "data_fim: deve ser uma data válida"),
        # Datas extremas (o "dia seguinte" de 31/12/9999 não existe: antes dava erro 500).
        ({"data_fim": "9999-12-31"}, "data_fim: deve ser uma data válida"),
        ({"data_inicio": "0001-01-01"}, "data_inicio: deve ser uma data válida"),
        # Números gigantes, que o banco não aceita (antes davam erro 500).
        ({"pagina": 10**20}, "pagina: deve ser menor ou igual a 100000"),
        ({"produto_id": 10**20}, "produto_id: deve ser menor ou igual a 2147483647"),
        ({"tipo": "venda"}, "tipo: use um destes valores:"),
        ({"por_pagina": 500}, "por_pagina: deve ser menor ou igual a 200"),
        ({"pagina": 0}, "pagina: deve ser maior ou igual a 1"),
    ],
)
def test_filtros_invalidos_respondem_422_em_portugues(cliente_logado, parametros, mensagem):
    resposta = cliente_logado.get(URL, params=parametros)

    assert resposta.status_code == 422
    assert mensagem in resposta.json()["detail"]


def test_pagina_alem_do_fim_vem_vazia(cliente_logado, sessao, produto, maria):
    gravar_no_historico(sessao, produto, maria, utc(2026, 3, 1, 12))

    resposta = cliente_logado.get(URL, params={"pagina": 100_000})

    assert ids(resposta) == []
    assert resposta.json()["total"] == 1


def test_filtro_no_dia_em_que_acabou_o_horario_de_verao(cliente_logado, sessao, produto, maria):
    # Na meia-noite de 17/02/2019 os relógios de São Paulo voltaram para 23:00 do
    # dia 16, que por isso teve 25 horas: de 16/02 02:00 UTC (ainda em -02:00)
    # até 17/02 03:00 UTC (já em -03:00).
    comeco = gravar_no_historico(sessao, produto, maria, utc(2019, 2, 16, 2, 0))
    fim = gravar_no_historico(sessao, produto, maria, utc(2019, 2, 17, 2, 59))  # a "hora repetida"
    gravar_no_historico(sessao, produto, maria, utc(2019, 2, 16, 1, 59))  # 15/02 23:59 local
    gravar_no_historico(sessao, produto, maria, utc(2019, 2, 17, 3, 0))  # 17/02 00:00 local

    resposta = cliente_logado.get(URL, params={"data_inicio": "2019-02-16", "data_fim": "2019-02-16"})

    assert ids(resposta) == [fim.id, comeco.id]


def test_mesmo_horario_nao_repete_nem_some_entre_paginas(cliente_logado, sessao, produto, maria):
    mesmo_instante = utc(2026, 3, 1, 12)
    criadas = [gravar_no_historico(sessao, produto, maria, mesmo_instante) for _ in range(3)]

    pagina_1 = ids(cliente_logado.get(URL, params={"por_pagina": 2, "pagina": 1}))
    pagina_2 = ids(cliente_logado.get(URL, params={"por_pagina": 2, "pagina": 2}))

    # Empate no horário: desempata pelo id (o maior, mais recente, primeiro).
    assert pagina_1 + pagina_2 == sorted((m.id for m in criadas), reverse=True)


def test_observacao_aceita_tabulacao_e_varias_linhas(cliente_logado, produto):
    resposta = registrar(cliente_logado, produto.id, "ajuste", 1, observacao="Contagem:\n\tprateleira 2\r\n\tok")

    assert resposta.status_code == 201
    assert resposta.json()["observacao"] == "Contagem:\n\tprateleira 2\r\n\tok"
