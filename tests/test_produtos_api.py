"""Testes da API de produtos (/api/produtos)."""

import pytest

from app.models import Produto
from app.services import produtos as servico_produtos

URL = "/api/produtos"


def dados_produto(**alteracoes) -> dict:
    """Corpo válido de cadastro; cada teste muda só o que interessa."""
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
    return dados


def cadastrar(cliente, **alteracoes) -> dict:
    resposta = cliente.post(URL, json=dados_produto(**alteracoes))
    assert resposta.status_code == 201, resposta.json()
    return resposta.json()


def dados_edicao(produto: dict, **alteracoes) -> dict:
    """Corpo de edição (PUT) a partir de um produto devolvido pela API."""
    campos = ["nome", "categoria", "codigo_interno", "ean", "custo_centavos",
              "preco_venda_centavos", "estoque_minimo", "ativo"]
    dados = {campo: produto[campo] for campo in campos}
    dados.update(alteracoes)
    return dados


# --- Login obrigatório ---------------------------------------------------


@pytest.mark.parametrize(
    "metodo, caminho",
    [("get", URL), ("post", URL), ("get", f"{URL}/1"), ("put", f"{URL}/1"), ("get", f"{URL}/categorias")],
)
def test_todas_as_rotas_exigem_login(cliente, metodo, caminho):
    resposta = getattr(cliente, metodo)(caminho)

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Faça login para continuar."}


# --- Cadastro ------------------------------------------------------------


def test_cadastra_produto(cliente_logado):
    produto = cadastrar(cliente_logado)

    assert produto["id"] > 0
    assert produto["nome"] == "Cabo USB-C 1m"
    assert produto["preco_venda_centavos"] == 1990
    assert produto["estoque_atual"] == 0
    assert produto["ativo"] is True
    assert produto["abaixo_do_minimo"] is True  # 0 unidades, mínimo 5


def test_cadastro_normaliza_textos(cliente_logado):
    produto = cadastrar(cliente_logado, nome="  Cabo USB-C  ", codigo_interno=" cab-001 ", ean="")

    assert produto["nome"] == "Cabo USB-C"
    assert produto["codigo_interno"] == "CAB-001"
    assert produto["ean"] is None  # vazio = sem código de barras


def test_cadastro_sem_ean(cliente_logado):
    dados = dados_produto()
    del dados["ean"]

    resposta = cliente_logado.post(URL, json=dados)

    assert resposta.status_code == 201
    assert resposta.json()["ean"] is None


@pytest.mark.parametrize(
    "campo, valor, mensagem",
    [
        ("custo_centavos", -1, "custo_centavos: deve ser maior ou igual a 0"),
        ("preco_venda_centavos", 19.9, "preco_venda_centavos: deve ser um número inteiro"),
        ("preco_venda_centavos", "1990", "preco_venda_centavos: deve ser um número inteiro"),
        ("custo_centavos", 1_000_000_001, "custo_centavos: deve ser menor ou igual a 1000000000"),
        ("estoque_minimo", -5, "estoque_minimo: deve ser maior ou igual a 0"),
        ("nome", "   ", "nome: deve ter pelo menos 1 caractere(s)"),
        ("nome", "x" * 121, "nome: deve ter no máximo 120 caracteres"),
        ("codigo_interno", "CAB 001", "codigo_interno: use só letras sem acento, números e os símbolos"),
        ("ean", "789123456789X", "ean: o código de barras deve ter 8, 12, 13 ou 14 números"),
        ("ean", "12345", "ean: o código de barras deve ter 8, 12, 13 ou 14 números"),
        ("ean", "7891234567890", "ean: código de barras inválido (o último dígito não confere)"),
    ],
)
def test_cadastro_recusa_dados_invalidos_em_portugues(cliente_logado, campo, valor, mensagem):
    resposta = cliente_logado.post(URL, json=dados_produto(**{campo: valor}))

    assert resposta.status_code == 422
    assert mensagem in resposta.json()["detail"]


def test_cadastro_recusa_campo_obrigatorio_faltando(cliente_logado):
    dados = dados_produto()
    del dados["preco_venda_centavos"]

    resposta = cliente_logado.post(URL, json=dados)

    assert resposta.status_code == 422
    assert "preco_venda_centavos: campo obrigatório" in resposta.json()["detail"]


def test_cadastro_nao_aceita_estoque_atual(cliente_logado):
    # O estoque só muda por movimentações, nunca direto no cadastro.
    resposta = cliente_logado.post(URL, json=dados_produto(estoque_atual=100))

    assert resposta.status_code == 422
    assert "estoque_atual: campo não permitido" in resposta.json()["detail"]


def test_cadastro_recusa_codigo_interno_repetido_mesmo_em_minusculas(cliente_logado):
    cadastrar(cliente_logado, codigo_interno="CAB-001", ean=None)

    resposta = cliente_logado.post(URL, json=dados_produto(codigo_interno="cab-001", ean=None))

    assert resposta.status_code == 409
    assert resposta.json() == {
        "detail": "O código interno 'CAB-001' já é usado pelo produto 'Cabo USB-C 1m'."
    }


def test_cadastro_recusa_ean_repetido(cliente_logado):
    cadastrar(cliente_logado, codigo_interno="CAB-001", ean="7891234567895")

    resposta = cliente_logado.post(URL, json=dados_produto(codigo_interno="CAB-002", ean="7891234567895"))

    assert resposta.status_code == 409
    assert "O código de barras 7891234567895 já é usado" in resposta.json()["detail"]


# --- Consulta ------------------------------------------------------------


def test_obtem_produto_pelo_id(cliente_logado):
    produto = cadastrar(cliente_logado)

    resposta = cliente_logado.get(f"{URL}/{produto['id']}")

    assert resposta.status_code == 200
    assert resposta.json() == produto


def test_produto_inexistente_responde_404(cliente_logado):
    resposta = cliente_logado.get(f"{URL}/9999")

    assert resposta.status_code == 404
    assert resposta.json() == {"detail": "Produto não encontrado."}


@pytest.fixture
def tres_produtos(cliente_logado):
    cadastrar(cliente_logado, nome="Película iPhone 15", categoria="Películas",
              codigo_interno="PEL-015", ean="7894900011517")
    cadastrar(cliente_logado, nome="Cabo USB-C 1m", categoria="Cabos",
              codigo_interno="CAB-001", ean="7891234567895")
    cadastrar(cliente_logado, nome="Carregador 20W", categoria="Carregadores",
              codigo_interno="CAR-020", ean=None, estoque_minimo=0)
    return cliente_logado


def nomes(resposta) -> list[str]:
    assert resposta.status_code == 200
    return [produto["nome"] for produto in resposta.json()]


def test_lista_em_ordem_de_nome(tres_produtos):
    assert nomes(tres_produtos.get(URL)) == ["Cabo USB-C 1m", "Carregador 20W", "Película iPhone 15"]


@pytest.mark.parametrize(
    "busca, esperado",
    [
        ("cabo", ["Cabo USB-C 1m"]),  # parte do nome, sem diferenciar maiúsculas
        ("pel-0", ["Película iPhone 15"]),  # parte do código interno
        ("78949", ["Película iPhone 15"]),  # parte do EAN
        ("%", []),  # símbolos de busca do SQL são tratados como texto comum
        ("nada-disso", []),
    ],
)
def test_busca_por_nome_codigo_ou_ean(tres_produtos, busca, esperado):
    assert nomes(tres_produtos.get(URL, params={"busca": busca})) == esperado


def test_filtra_por_categoria_sem_diferenciar_maiusculas(tres_produtos):
    assert nomes(tres_produtos.get(URL, params={"categoria": "CABOS"})) == ["Cabo USB-C 1m"]


def test_filtra_abaixo_do_minimo(tres_produtos):
    # Estoque zero em todos; só o carregador tem mínimo 0 (não está abaixo).
    abaixo = nomes(tres_produtos.get(URL, params={"abaixo_do_minimo": True}))
    nao_abaixo = nomes(tres_produtos.get(URL, params={"abaixo_do_minimo": False}))

    assert abaixo == ["Cabo USB-C 1m", "Película iPhone 15"]
    assert nao_abaixo == ["Carregador 20W"]


def test_filtra_por_ativo(tres_produtos, sessao):
    carregador = sessao.query(Produto).filter_by(codigo_interno="CAR-020").one()
    carregador.ativo = False
    sessao.commit()

    assert nomes(tres_produtos.get(URL, params={"ativo": True})) == ["Cabo USB-C 1m", "Película iPhone 15"]
    assert nomes(tres_produtos.get(URL, params={"ativo": False})) == ["Carregador 20W"]


def test_lista_categorias_sem_repetir_em_ordem(tres_produtos):
    cadastrar(tres_produtos, nome="Cabo Lightning", categoria="Cabos", codigo_interno="CAB-002", ean=None)

    resposta = tres_produtos.get(f"{URL}/categorias")

    assert resposta.json() == ["Cabos", "Carregadores", "Películas"]


# --- Edição --------------------------------------------------------------


def test_edita_produto(cliente_logado):
    produto = cadastrar(cliente_logado)

    resposta = cliente_logado.put(
        f"{URL}/{produto['id']}", json=dados_edicao(produto, preco_venda_centavos=2490, nome="Cabo USB-C 2m")
    )

    assert resposta.status_code == 200
    assert resposta.json()["preco_venda_centavos"] == 2490
    assert resposta.json()["nome"] == "Cabo USB-C 2m"


def test_edicao_pode_desativar_o_produto(cliente_logado):
    produto = cadastrar(cliente_logado)

    resposta = cliente_logado.put(f"{URL}/{produto['id']}", json=dados_edicao(produto, ativo=False))

    assert resposta.json()["ativo"] is False


def test_edicao_mantendo_o_proprio_codigo_e_ean_e_permitida(cliente_logado):
    produto = cadastrar(cliente_logado)

    resposta = cliente_logado.put(f"{URL}/{produto['id']}", json=dados_edicao(produto))

    assert resposta.status_code == 200


def test_edicao_recusa_codigo_de_outro_produto(cliente_logado):
    cadastrar(cliente_logado, codigo_interno="CAB-001", ean=None)
    outro = cadastrar(cliente_logado, nome="Cabo Lightning", codigo_interno="CAB-002", ean=None)

    resposta = cliente_logado.put(f"{URL}/{outro['id']}", json=dados_edicao(outro, codigo_interno="CAB-001"))

    assert resposta.status_code == 409
    assert "já é usado pelo produto 'Cabo USB-C 1m'" in resposta.json()["detail"]


def test_edicao_nao_altera_o_estoque_atual(cliente_logado):
    produto = cadastrar(cliente_logado)

    resposta = cliente_logado.put(f"{URL}/{produto['id']}", json=dados_edicao(produto, estoque_atual=50))

    assert resposta.status_code == 422
    assert "estoque_atual: campo não permitido" in resposta.json()["detail"]


def test_edicao_exige_o_campo_ativo(cliente_logado):
    produto = cadastrar(cliente_logado)
    dados = dados_edicao(produto)
    del dados["ativo"]

    resposta = cliente_logado.put(f"{URL}/{produto['id']}", json=dados)

    assert resposta.status_code == 422
    assert "ativo: campo obrigatório" in resposta.json()["detail"]


def test_edicao_de_produto_inexistente_responde_404(cliente_logado):
    produto = cadastrar(cliente_logado)

    resposta = cliente_logado.put(f"{URL}/9999", json=dados_edicao(produto))

    assert resposta.status_code == 404


# --- Casos especiais apontados na revisão -------------------------------


@pytest.mark.parametrize(
    "campo, valor, mensagem",
    [
        # "²" e algarismos de outros alfabetos não são números de código de barras.
        ("ean", "7891234567²95", "ean: o código de barras deve ter 8, 12, 13 ou 14 números"),
        ("ean", "٧٨٩١٢٣٤٥٦٧٨٩٥", "ean: o código de barras deve ter 8, 12, 13 ou 14 números"),
        # "ß" em maiúsculo vira "SS": 30 caracteres virariam 60 (estoura o banco).
        ("codigo_interno", "ß" * 30, "codigo_interno: use só letras sem acento"),
        # Caractere nulo: o PostgreSQL não aceita.
        ("nome", "Cabo\x00USB", "nome: contém um caractere inválido"),
        ("categoria", "Cabos\x00", "categoria: contém um caractere inválido"),
        ("nome", "Cabo\x0bUSB", "nome: contém um caractere inválido"),
    ],
)
def test_cadastro_recusa_caracteres_especiais_problematicos(cliente_logado, campo, valor, mensagem):
    resposta = cliente_logado.post(URL, json=dados_produto(**{campo: valor}))

    assert resposta.status_code == 422
    assert mensagem in resposta.json()["detail"]


@pytest.mark.parametrize("filtro", ["busca", "categoria"])
def test_filtros_recusam_caractere_nulo(cliente_logado, filtro):
    resposta = cliente_logado.get(URL, params={filtro: "cabo\x00"})

    assert resposta.status_code == 422
    assert f"{filtro}: contém um caractere inválido" in resposta.json()["detail"]


def test_busca_e_categoria_ignoram_maiusculas_tambem_com_acento(tres_produtos):
    # O lower() original do SQLite não conhece acentos ("Í" ficaria "Í").
    assert nomes(tres_produtos.get(URL, params={"categoria": "PELÍCULAS"})) == ["Película iPhone 15"]
    assert nomes(tres_produtos.get(URL, params={"busca": "PELÍC"})) == ["Película iPhone 15"]


def test_categorias_iguais_com_maiusculas_diferentes_aparecem_uma_vez(cliente_logado):
    cadastrar(cliente_logado, categoria="Cabos", codigo_interno="CAB-001", ean=None)
    cadastrar(cliente_logado, categoria="Cabos", codigo_interno="CAB-002", ean=None)
    cadastrar(cliente_logado, categoria="CABOS", codigo_interno="CAB-003", ean=None)

    # Aparece a grafia usada em mais produtos.
    assert cliente_logado.get(f"{URL}/categorias").json() == ["Cabos"]


@pytest.mark.parametrize(
    "campo_repetido, mensagem",
    [
        ("codigo_interno", "O código interno 'CAB-001' já está em uso."),
        ("ean", "O código de barras 7891234567895 já está em uso."),
    ],
)
def test_repeticao_barrada_so_pelo_banco_vira_409_em_portugues(
    cliente_logado, monkeypatch, campo_repetido, mensagem
):
    # Simula duas pessoas salvando ao mesmo tempo: a verificação prévia não
    # enxerga o outro produto, e só a regra de "único" do banco barra.
    cadastrar(cliente_logado, codigo_interno="CAB-001", ean="7891234567895")
    monkeypatch.setattr(servico_produtos, "_recusar_repetidos", lambda *args, **kwargs: None)
    outro = {"codigo_interno": "CAB-002", "ean": "4006381333931"}
    outro[campo_repetido] = {"codigo_interno": "CAB-001", "ean": "7891234567895"}[campo_repetido]

    resposta = cliente_logado.post(URL, json=dados_produto(**outro))

    assert resposta.status_code == 409
    assert resposta.json() == {"detail": mensagem}


@pytest.mark.parametrize("metodo", ["get", "put"])
def test_id_gigante_na_url_responde_422_e_nao_500(cliente_logado, metodo):
    resposta = getattr(cliente_logado, metodo)(f"/api/produtos/{2**31}", **({"json": {}} if metodo == "put" else {}))

    assert resposta.status_code == 422
    assert "produto_id: deve ser menor ou igual a 2147483647" in resposta.json()["detail"]


@pytest.mark.parametrize("filtro, tamanho", [("busca", 121), ("categoria", 61)])
def test_filtro_longo_demais_responde_mensagem_clara(cliente_logado, filtro, tamanho):
    resposta = cliente_logado.get("/api/produtos", params={filtro: "x" * tamanho})

    assert resposta.status_code == 422
    assert f"{filtro}: deve ter no máximo {tamanho - 1} caracteres" in resposta.json()["detail"]


def test_filtros_vazios_valem_como_sem_filtro(cliente_logado):
    cadastrar(cliente_logado, codigo_interno="CAB-001", ean=None)
    cadastrar(cliente_logado, codigo_interno="CAR-001", ean=None, nome="Carregador", categoria="Carregadores")

    sem_filtro = cliente_logado.get(URL)
    filtros_vazios = cliente_logado.get(URL, params={"busca": "", "categoria": ""})

    assert filtros_vazios.status_code == 200
    assert filtros_vazios.json() == sem_filtro.json()
    assert len(sem_filtro.json()) == 2
