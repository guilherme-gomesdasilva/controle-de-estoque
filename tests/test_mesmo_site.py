"""Pedidos que mudam dados, vindos de outro site, são recusados (app/mesmo_site.py)."""

import pytest

from app.mesmo_site import MENSAGEM
from tests.dados_teste import SENHA_MARIA


@pytest.mark.parametrize("origem", ["cross-site", "same-site"])
def test_logout_vindo_de_outro_site_e_recusado(cliente_logado, origem):
    resposta = cliente_logado.post("/api/auth/logout", headers={"Sec-Fetch-Site": origem})

    assert resposta.status_code == 403
    assert resposta.json() == {"detail": MENSAGEM}
    assert "set-cookie" not in resposta.headers  # o cookie de login continua
    assert cliente_logado.get("/api/auth/eu").status_code == 200


@pytest.mark.parametrize("origem", ["same-origin", "none"])
def test_logout_vindo_deste_site_funciona(cliente_logado, origem):
    resposta = cliente_logado.post("/api/auth/logout", headers={"Sec-Fetch-Site": origem})

    assert resposta.status_code == 204


def test_login_vindo_de_outro_site_e_recusado(cliente, maria):
    # Sem isto, outro site poderia logar a pessoa numa conta que não é dela.
    resposta = cliente.post(
        "/api/auth/login",
        json={"nome_usuario": "maria", "senha": SENHA_MARIA},
        headers={"Sec-Fetch-Site": "cross-site"},
    )

    assert resposta.status_code == 403
    assert "set-cookie" not in resposta.headers


def test_alteracao_de_dados_vinda_de_outro_site_e_recusada(cliente_logado):
    resposta = cliente_logado.post(
        "/api/movimentacoes",
        json={"produto_id": 1, "tipo": "entrada", "quantidade": 1},
        headers={"Sec-Fetch-Site": "cross-site"},
    )

    assert resposta.status_code == 403


def test_consulta_vinda_de_outro_site_continua_permitida(cliente_logado):
    # GET não muda nada; o que protege a leitura é o cookie SameSite=Strict.
    resposta = cliente_logado.get("/api/auth/eu", headers={"Sec-Fetch-Site": "cross-site"})

    assert resposta.status_code == 200


def test_navegador_antigo_sem_sec_fetch_site_e_conferido_pelo_origin(cliente_logado):
    de_fora = cliente_logado.post("/api/auth/logout", headers={"Origin": "https://site-malicioso.example"})
    daqui = cliente_logado.post("/api/auth/logout", headers={"Origin": "https://testserver"})

    assert de_fora.status_code == 403
    assert daqui.status_code == 204


@pytest.mark.parametrize("metodo", ["PUT", "PATCH", "DELETE"])
def test_todos_os_metodos_que_mudam_dados_sao_protegidos(cliente_logado, metodo):
    # A recusa vem antes de a rota existir ou não: o método já basta.
    resposta = cliente_logado.request(metodo, "/api/produtos/1", json={}, headers={"Sec-Fetch-Site": "cross-site"})

    assert resposta.status_code == 403


@pytest.mark.parametrize(
    "origem",
    ["null", "https://testserver.example", "http://testserver:8080", "http://[::1", "https://", "lixo"],
)
def test_origin_diferente_ou_nulo_e_recusado(cliente_logado, origem):
    resposta = cliente_logado.post("/api/auth/logout", headers={"Origin": origem})

    assert resposta.status_code == 403


def test_origin_com_maiusculas_continua_sendo_este_site(cliente_logado):
    resposta = cliente_logado.post("/api/auth/logout", headers={"Origin": "https://TestServer"})

    assert resposta.status_code == 204


@pytest.mark.parametrize(
    ("host", "origem"),
    [
        ("testserver:443", "https://testserver"),  # proxy que escreve a porta padrão
        ("testserver", "https://testserver:443"),
        ("[::1]:8000", "http://[0:0:0:0:0:0:0:1]:8000"),  # o mesmo IPv6 escrito de outro jeito
    ],
)
def test_mesmo_endereco_escrito_de_outra_forma_e_aceito(cliente_logado, host, origem):
    resposta = cliente_logado.post("/api/auth/logout", headers={"Host": host, "Origin": origem})

    assert resposta.status_code == 204


def test_pedido_sem_cabecalhos_de_navegador_e_aceito(cliente_logado):
    # curl, scripts e estes testes não mandam Sec-Fetch-Site nem Origin.
    assert cliente_logado.post("/api/auth/logout").status_code == 204


def test_recusa_tambem_leva_os_cabecalhos_de_seguranca(cliente):
    resposta = cliente.post("/api/auth/logout", headers={"Sec-Fetch-Site": "cross-site"})

    assert resposta.headers["Cache-Control"] == "no-store"
    assert resposta.headers["X-Content-Type-Options"] == "nosniff"
