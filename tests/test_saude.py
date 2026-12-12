"""Testes da rota /saude."""

from fastapi.testclient import TestClient

from app.main import app

cliente = TestClient(app)


def test_saude_responde_ok():
    resposta = cliente.get("/saude")

    assert resposta.status_code == 200
    assert resposta.json() == {"ok": True}
