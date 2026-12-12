"""Testes das rotas de login, logout e "quem sou eu" (/api/auth)."""

from datetime import timedelta

import jwt

from app.config import obter_configuracoes
from app.dependencias import NOME_COOKIE_SESSAO
from app.models.tipos import agora_utc
from app.seguranca import ALGORITMO_TOKEN, criar_token_sessao
from tests.dados_teste import SENHA_MARIA


def fazer_login(cliente, nome_usuario="maria", senha=SENHA_MARIA):
    return cliente.post("/api/auth/login", json={"nome_usuario": nome_usuario, "senha": senha})


# --- Login ---------------------------------------------------------------


def test_login_certo_devolve_o_usuario_sem_o_hash(cliente, maria):
    resposta = fazer_login(cliente)

    assert resposta.status_code == 200
    assert resposta.json() == {"id": maria.id, "nome_usuario": "maria", "nome": "Maria Silva"}


def test_login_grava_cookie_protegido(cliente, maria):
    resposta = fazer_login(cliente)

    cookie = resposta.headers["set-cookie"].lower()
    assert cookie.startswith(f"{NOME_COOKIE_SESSAO}=")
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "secure" in cookie
    assert "max-age=28800" in cookie  # 8 horas


def test_login_aceita_nome_de_usuario_com_maiusculas_e_espacos(cliente, maria):
    assert fazer_login(cliente, nome_usuario="  MARIA ").status_code == 200


def test_senha_errada_e_usuario_inexistente_dao_a_mesma_mensagem(cliente, maria):
    senha_errada = fazer_login(cliente, senha="senha-errada")
    usuario_inexistente = fazer_login(cliente, nome_usuario="ninguem")

    assert senha_errada.status_code == usuario_inexistente.status_code == 401
    assert senha_errada.json() == usuario_inexistente.json() == {"detail": "Usuário ou senha incorretos."}
    assert "set-cookie" not in senha_errada.headers


def test_usuario_desativado_nao_entra(cliente, maria, sessao):
    maria.ativo = False
    sessao.commit()

    resposta = fazer_login(cliente)

    assert resposta.status_code == 401
    assert "desativado" in resposta.json()["detail"]
    assert "set-cookie" not in resposta.headers


def test_login_sem_senha_responde_em_portugues(cliente):
    resposta = cliente.post("/api/auth/login", json={"nome_usuario": "maria"})

    assert resposta.status_code == 422
    assert resposta.json()["detail"] == "Dados inválidos. senha: campo obrigatório."
    assert resposta.json()["erros"] == [{"campo": "senha", "mensagem": "campo obrigatório"}]


def test_login_com_json_invalido_responde_em_portugues(cliente):
    resposta = cliente.post(
        "/api/auth/login", content="isto não é json", headers={"Content-Type": "application/json"}
    )

    assert resposta.status_code == 422
    assert "não é um JSON válido" in resposta.json()["detail"]


def test_login_recusa_senha_gigante_antes_de_calcular_o_hash(cliente, maria):
    resposta = fazer_login(cliente, senha="x" * 129)

    assert resposta.status_code == 422
    assert "no máximo 128 caracteres" in resposta.json()["detail"]


# --- Quem sou eu (rota protegida) ----------------------------------------


def test_eu_sem_login_responde_401_em_portugues(cliente):
    resposta = cliente.get("/api/auth/eu")

    assert resposta.status_code == 401
    assert resposta.json() == {"detail": "Faça login para continuar."}


def test_eu_com_login_devolve_o_usuario(cliente_logado, maria):
    resposta = cliente_logado.get("/api/auth/eu")

    assert resposta.status_code == 200
    assert resposta.json()["nome_usuario"] == "maria"


def test_eu_recusa_token_alterado(cliente, maria):
    token = criar_token_sessao(maria.id)
    cliente.cookies.set(NOME_COOKIE_SESSAO, token[:-2] + "xx")

    assert cliente.get("/api/auth/eu").status_code == 401


def test_eu_recusa_token_assinado_com_outra_chave(cliente, maria):
    conteudo = {"sub": str(maria.id), "exp": agora_utc() + timedelta(hours=1)}
    token_falso = jwt.encode(conteudo, "outra-chave-qualquer-com-32-caracteres!!", algorithm=ALGORITMO_TOKEN)
    cliente.cookies.set(NOME_COOKIE_SESSAO, token_falso)

    assert cliente.get("/api/auth/eu").status_code == 401


def test_eu_recusa_token_vencido(cliente, maria):
    conteudo = {"sub": str(maria.id), "exp": agora_utc() - timedelta(minutes=1)}
    token_vencido = jwt.encode(conteudo, obter_configuracoes().secret_key, algorithm=ALGORITMO_TOKEN)
    cliente.cookies.set(NOME_COOKIE_SESSAO, token_vencido)

    assert cliente.get("/api/auth/eu").status_code == 401


def test_eu_recusa_token_sem_algoritmo(cliente, maria):
    # Ataque clássico: token "sem assinatura" (alg=none). Deve ser recusado.
    token_sem_assinatura = jwt.encode(
        {"sub": str(maria.id), "exp": agora_utc() + timedelta(hours=1)}, None, algorithm="none"
    )
    cliente.cookies.set(NOME_COOKIE_SESSAO, token_sem_assinatura)

    assert cliente.get("/api/auth/eu").status_code == 401


def test_eu_recusa_token_de_usuario_que_nao_existe(cliente, maria):
    cliente.cookies.set(NOME_COOKIE_SESSAO, criar_token_sessao(9999))

    assert cliente.get("/api/auth/eu").status_code == 401


def test_usuario_desativado_depois_do_login_perde_o_acesso(cliente_logado, maria, sessao):
    maria.ativo = False
    sessao.commit()

    assert cliente_logado.get("/api/auth/eu").status_code == 401


# --- Logout --------------------------------------------------------------


def test_logout_apaga_o_cookie(cliente_logado):
    resposta = cliente_logado.post("/api/auth/logout")

    assert resposta.status_code == 204
    assert cliente_logado.get("/api/auth/eu").status_code == 401


def test_logout_sem_estar_logado_tambem_funciona(cliente):
    assert cliente.post("/api/auth/logout").status_code == 204


def test_login_recusa_caractere_nulo_no_usuario(cliente):
    resposta = fazer_login(cliente, nome_usuario="maria\x00")

    assert resposta.status_code == 422
    assert "nome_usuario: contém um caractere inválido" in resposta.json()["detail"]
