"""Testes das regras de usuários (app/services/usuarios.py)."""

import pytest

from app.models import Usuario
from app.seguranca import verificar_senha
from app.services import usuarios
from app.services.usuarios import UsuarioInvalido, criar_usuario

SENHA_VALIDA = "senha-forte-123"


def test_cria_usuario_guardando_so_o_hash_da_senha(sessao):
    usuario = criar_usuario(sessao, "maria", "Maria Silva", SENHA_VALIDA)

    guardado = sessao.get(Usuario, usuario.id)
    assert guardado.nome_usuario == "maria"
    assert guardado.nome == "Maria Silva"
    assert guardado.senha_hash != SENHA_VALIDA
    assert verificar_senha(SENHA_VALIDA, guardado.senha_hash)


def test_normaliza_nome_de_usuario_e_nome(sessao):
    usuario = criar_usuario(sessao, "  Maria.Silva ", "  Maria Silva  ", SENHA_VALIDA)

    assert usuario.nome_usuario == "maria.silva"
    assert usuario.nome == "Maria Silva"


def test_recusa_nome_de_usuario_repetido_mesmo_com_maiusculas(sessao):
    criar_usuario(sessao, "maria", "Maria Silva", SENHA_VALIDA)

    with pytest.raises(UsuarioInvalido, match="Já existe um usuário chamado 'maria'"):
        criar_usuario(sessao, "MARIA", "Outra Maria", SENHA_VALIDA)


@pytest.mark.parametrize(
    "nome_usuario_invalido",
    ["ab", "maria silva", "joão", "maria@loja", "x" * 51, ""],
)
def test_recusa_nome_de_usuario_em_formato_invalido(sessao, nome_usuario_invalido):
    with pytest.raises(UsuarioInvalido, match="O nome de usuário deve ter de 3 a 50 caracteres"):
        criar_usuario(sessao, nome_usuario_invalido, "Maria Silva", SENHA_VALIDA)


def test_recusa_nome_em_branco(sessao):
    with pytest.raises(UsuarioInvalido, match="Informe o nome da pessoa"):
        criar_usuario(sessao, "maria", "   ", SENHA_VALIDA)


def test_recusa_nome_longo_demais(sessao):
    with pytest.raises(UsuarioInvalido, match="no máximo 100 caracteres"):
        criar_usuario(sessao, "maria", "M" * 101, SENHA_VALIDA)


def test_recusa_senha_curta(sessao):
    with pytest.raises(UsuarioInvalido, match="A senha deve ter pelo menos 8 caracteres"):
        criar_usuario(sessao, "maria", "Maria Silva", "1234567")


def test_recusa_senha_longa_demais(sessao):
    with pytest.raises(UsuarioInvalido, match="A senha pode ter no máximo 128 caracteres"):
        criar_usuario(sessao, "maria", "Maria Silva", "s" * 129)


def test_usuario_invalido_nao_e_gravado(sessao):
    with pytest.raises(UsuarioInvalido):
        criar_usuario(sessao, "maria", "Maria Silva", "curta")

    assert sessao.query(Usuario).count() == 0


def test_login_repetido_ao_mesmo_tempo_vira_erro_em_portugues_sem_o_hash(sessao, monkeypatch):
    # Simula a corrida: outra pessoa grava "maria" logo depois da nossa
    # verificação. Para isso, a verificação "não enxerga" o usuário existente.
    criar_usuario(sessao, "maria", "Maria Silva", SENHA_VALIDA)
    monkeypatch.setattr(usuarios, "nome_usuario_em_uso", lambda _sessao, _nome: False)

    with pytest.raises(UsuarioInvalido, match="Já existe um usuário chamado 'maria'") as erro:
        criar_usuario(sessao, "maria", "Outra Maria", SENHA_VALIDA)

    # O erro original do banco (que traz o hash nos parâmetros) não é mostrado.
    assert erro.value.__suppress_context__ is True
    # A sessão continua utilizável depois do erro (rollback feito).
    assert sessao.query(Usuario).count() == 1
