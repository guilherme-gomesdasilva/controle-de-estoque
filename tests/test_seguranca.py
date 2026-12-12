"""Testes do hash de senha (app/seguranca.py)."""

from app.seguranca import gerar_hash_senha, verificar_senha


def test_hash_nao_contem_a_senha_e_usa_argon2():
    senha_hash = gerar_hash_senha("senha-secreta-123")

    assert "senha-secreta-123" not in senha_hash
    assert senha_hash.startswith("$argon2id$")


def test_verifica_a_senha_certa_e_recusa_a_errada():
    senha_hash = gerar_hash_senha("senha-secreta-123")

    assert verificar_senha("senha-secreta-123", senha_hash) is True
    assert verificar_senha("senha-errada", senha_hash) is False


def test_mesma_senha_gera_hashes_diferentes():
    # Por causa do "sal" aleatório: dois usuários com a mesma senha
    # não ficam com o mesmo hash no banco.
    assert gerar_hash_senha("mesma-senha") != gerar_hash_senha("mesma-senha")
