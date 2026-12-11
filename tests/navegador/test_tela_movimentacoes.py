"""Tela de movimentações (movimentacoes.html), no navegador."""

import re

import pytest
from playwright.sync_api import Page, expect

from tests.navegador.apoio import abrir, entrar
from tests.navegador.dados import criar_produto, desativar, registrar

EAN_DO_CABO = "7891234567895"


@pytest.fixture
def produtos(servidor) -> dict[str, int]:
    """Cabo (com código de barras), carregador e um produto desativado."""
    ids = {
        "cabo": criar_produto(servidor, ean=EAN_DO_CABO),
        "carregador": criar_produto(
            servidor, nome="Carregador USB 20W", categoria="Carregadores", codigo_interno="CAR-020", estoque_minimo=2
        ),
        "antigo": criar_produto(servidor, nome="Antigo", codigo_interno="ANT-001"),
    }
    desativar(servidor, ids["antigo"])
    return ids


@pytest.fixture
def tela(pagina: Page, produtos) -> Page:
    entrar(pagina)
    abrir(pagina, "/movimentacoes.html")
    esperar_a_lista_de_produtos(pagina)
    return pagina


def esperar_a_lista_de_produtos(tela: Page) -> None:
    expect(tela.locator("#produto_id option")).to_have_count(3)  # "Escolha..." + 2 ativos


def recarregar(tela: Page) -> None:
    """Recarrega a página (para ver dados novos) e espera a lista de produtos."""
    tela.reload()
    esperar_a_lista_de_produtos(tela)


def escolher_tipo(tela: Page, tipo: str) -> None:
    tela.check(f"input[name=tipo][value={tipo}]")


def registrar_pela_tela(tela: Page) -> str:
    """Clica em Registrar e devolve a mensagem de sucesso."""
    tela.click("#botao-registrar")
    aviso = tela.locator("#aviso-de-sucesso")
    expect(aviso).not_to_be_empty()
    return aviso.inner_text()


def escolher_cabo_pelo_codigo_de_barras(tela: Page) -> None:
    tela.fill("#busca-produto", EAN_DO_CABO)
    tela.press("#busca-produto", "Enter")


def test_lista_so_produtos_ativos_e_avisa_que_nao_ha_movimentacoes(tela: Page):
    expect(tela.locator("#produto_id")).not_to_contain_text("Antigo")
    expect(tela.locator("#recentes-vazio")).to_be_visible()


def test_campos_aparecem_conforme_o_tipo(tela: Page):
    expect(tela.locator("#parte-da-perda")).to_be_hidden()
    expect(tela.locator("#parte-do-ajuste")).to_be_hidden()
    expect(tela.locator("#observacao-obrigatoria")).to_have_text("opcional")

    escolher_tipo(tela, "perda")
    expect(tela.locator("#parte-da-perda")).to_be_visible()
    tela.check("input[name=motivo_perda][value=outro]")
    expect(tela.locator("#observacao-obrigatoria")).to_have_text("obrigatória")

    escolher_tipo(tela, "ajuste")
    expect(tela.locator("#parte-do-ajuste")).to_be_visible()
    expect(tela.locator("#parte-da-correcao")).to_be_visible()
    expect(tela.locator("#parte-da-perda")).to_be_hidden()


def test_sem_produto_e_sem_quantidade_marca_os_dois_campos(tela: Page):
    tela.click("#botao-registrar")

    expect(tela.locator("#erro-produto_id")).not_to_be_empty()
    expect(tela.locator("#erro-quantidade")).not_to_be_empty()


def test_codigo_de_barras_com_enter_escolhe_o_produto_e_vai_para_a_quantidade(tela: Page):
    escolher_cabo_pelo_codigo_de_barras(tela)

    expect(tela.locator("#produto_id option:checked")).to_contain_text("Cabo USB-C 1m")
    expect(tela.locator("#quantidade")).to_be_focused()
    expect(tela.locator("#estoque-do-produto")).to_have_text("Estoque atual: 0 unidade(s).")


def test_busca_com_varios_resultados_leva_para_a_lista_e_sem_resultado_avisa(tela: Page):
    tela.fill("#busca-produto", "USB")
    tela.press("#busca-produto", "Enter")
    expect(tela.locator("#produto_id")).to_be_focused()

    tela.fill("#busca-produto", "zzz-nada")
    expect(tela.locator("#produto_id option").first).to_have_text("Nenhum produto encontrado")


def test_entrada_registra_mantem_produto_e_tipo_e_volta_para_a_busca(tela: Page):
    escolher_cabo_pelo_codigo_de_barras(tela)
    tela.fill("#quantidade", "10")
    tela.press("#quantidade", "Enter")  # Enter na quantidade também envia
    expect(tela.locator("#aviso-de-sucesso")).to_have_text(
        'Entrada de 10 unidade(s) de "Cabo USB-C 1m" registrada. Estoque agora: 10.'
    )

    expect(tela.locator("#produto_id option:checked")).to_contain_text("estoque: 10")
    expect(tela.locator("#quantidade")).to_have_value("")
    expect(tela.locator("#busca-produto")).to_be_focused()


def test_saida_maior_que_o_estoque_e_recusada_com_mensagem_clara(tela: Page, servidor, produtos):
    registrar(servidor, produtos["cabo"], "entrada", 10)
    recarregar(tela)
    escolher_cabo_pelo_codigo_de_barras(tela)
    escolher_tipo(tela, "saida")
    tela.fill("#quantidade", "15")
    tela.click("#botao-registrar")

    expect(tela.locator("#aviso-do-formulario")).to_have_text(
        "Estoque insuficiente: o produto 'Cabo USB-C 1m' tem 10 unidade(s) e você tentou retirar 15."
    )


def test_perda_exige_motivo_e_observacao_quando_o_motivo_e_outro(tela: Page, servidor, produtos):
    registrar(servidor, produtos["cabo"], "entrada", 5)
    recarregar(tela)
    escolher_cabo_pelo_codigo_de_barras(tela)
    escolher_tipo(tela, "perda")
    tela.fill("#quantidade", "1")

    tela.click("#botao-registrar")
    expect(tela.locator("#erro-motivo_perda")).to_have_text("Escolha o motivo da perda.")
    # O erro do grupo vale para todas as opções (para o leitor de tela).
    for opcao in tela.locator("input[name=motivo_perda]").all():
        expect(opcao).to_have_attribute("aria-invalid", "true")

    tela.check("input[name=motivo_perda][value=outro]")
    expect(tela.locator("#erro-motivo_perda")).to_be_empty()
    tela.click("#botao-registrar")
    expect(tela.locator("#erro-observacao")).to_have_text("Explique o que aconteceu.")

    tela.check("input[name=motivo_perda][value=quebra]")
    tela.fill("#observacao", "Caiu da prateleira <b>2</b>")
    assert "Perda de 1" in registrar_pela_tela(tela)
    expect(tela.locator("input[name=motivo_perda][value=quebra]")).not_to_be_checked()
    expect(tela.locator("#observacao")).to_have_value("")
    expect(tela.locator("#recentes")).to_contain_text("Quebra · Caiu da prateleira <b>2</b>")
    expect(tela.locator("#recentes b")).to_have_count(0)


def test_ajuste_para_menos_corrigindo_uma_movimentacao(tela: Page, servidor, produtos):
    registrar(servidor, produtos["cabo"], "entrada", 10)
    saida = registrar(servidor, produtos["cabo"], "saida", 3)
    recarregar(tela)
    escolher_cabo_pelo_codigo_de_barras(tela)
    escolher_tipo(tela, "ajuste")
    tela.check("input[name=direcao][value=diminuir]")
    tela.fill("#quantidade", "2")

    tela.click("#botao-registrar")
    expect(tela.locator("#erro-observacao")).to_have_text("Explique o motivo do ajuste.")

    tela.fill("#observacao", "Contagem mostrou 2 a menos")
    tela.fill("#movimentacao_corrigida_id", str(saida))
    assert registrar_pela_tela(tela) == 'Ajuste de −2 unidade(s) em "Cabo USB-C 1m" registrado. Estoque agora: 5.'
    primeira_linha = tela.locator("#recentes tr").first
    expect(primeira_linha).to_contain_text("−2")
    expect(primeira_linha).to_contain_text(f"corrige o nº {saida}")


def test_correcao_de_movimentacao_inexistente_e_recusada(tela: Page):
    escolher_cabo_pelo_codigo_de_barras(tela)
    escolher_tipo(tela, "ajuste")
    tela.fill("#quantidade", "1")
    tela.fill("#observacao", "teste")
    tela.fill("#movimentacao_corrigida_id", "9999")
    tela.click("#botao-registrar")

    expect(tela.locator("#aviso-do-formulario")).to_have_text("A movimentação a corrigir não foi encontrada.")


def test_limites_sao_conferidos_na_tela(tela: Page):
    escolher_cabo_pelo_codigo_de_barras(tela)
    tela.fill("#quantidade", "1000001")
    tela.click("#botao-registrar")
    expect(tela.locator("#erro-quantidade")).to_contain_text("1.000.000")

    escolher_tipo(tela, "ajuste")
    tela.fill("#quantidade", "1")
    tela.fill("#observacao", "x")
    tela.fill("#movimentacao_corrigida_id", "0")
    tela.click("#botao-registrar")
    expect(tela.locator("#erro-movimentacao_corrigida_id")).not_to_be_empty()


def test_trocar_de_tipo_apaga_erros_que_nao_valem_mais(tela: Page):
    escolher_tipo(tela, "ajuste")
    tela.click("#botao-registrar")
    expect(tela.locator("#erro-observacao")).not_to_be_empty()

    escolher_tipo(tela, "entrada")  # a observação passa a ser opcional
    expect(tela.locator("#erro-observacao")).to_be_empty()
    expect(tela.locator("#observacao")).to_have_attribute("aria-invalid", "false")


def test_ultimas_movimentacoes_mais_nova_primeiro_com_data_brasileira(tela: Page, servidor, produtos):
    registrar(servidor, produtos["cabo"], "entrada", 10)
    registrar(servidor, produtos["cabo"], "saida", 3)
    recarregar(tela)

    linhas = tela.locator("#recentes tr")
    expect(linhas).to_have_count(2)
    expect(linhas.first).to_contain_text("−3")
    expect(linhas.nth(1)).to_contain_text("+10")
    expect(linhas.first.locator("td").first).to_have_text(re.compile(r"\d{2}/\d{2}/\d{4}, \d{2}:\d{2}"))


def test_endereco_com_produto_e_tipo_ja_escolhe_os_dois(pagina: Page, produtos):
    entrar(pagina)
    abrir(pagina, f"/movimentacoes.html?produto_id={produtos['carregador']}&tipo=saida")

    expect(pagina.locator("#produto_id")).to_have_value(str(produtos["carregador"]))
    expect(pagina.locator("input[name=tipo][value=saida]")).to_be_checked()


def test_tipo_invalido_no_endereco_e_ignorado(pagina: Page, produtos):
    entrar(pagina)
    abrir(pagina, "/movimentacoes.html?tipo=toString")

    expect(pagina.locator("input[name=tipo][value=entrada]")).to_be_checked()


def test_no_celular_nao_ha_rolagem_lateral(tela: Page, servidor, produtos):
    registrar(servidor, produtos["cabo"], "entrada", 10)
    tela.set_viewport_size({"width": 390, "height": 800})
    recarregar(tela)
    escolher_tipo(tela, "perda")

    expect(tela.locator("#recentes tr")).to_contain_text("Quantidade: +10")
    assert tela.evaluate("document.documentElement.scrollWidth") <= 390
