"""Testes da tabela de usuários e do tipo DataHoraUTC."""

from datetime import UTC, datetime, timedelta, timezone

import pytest
from sqlalchemy.exc import IntegrityError, StatementError

from app.models import Usuario


def criar_usuario(nome_usuario: str = "maria") -> Usuario:
    return Usuario(nome_usuario=nome_usuario, nome="Maria Silva", senha_hash="hash-qualquer")


def test_usuario_novo_comeca_ativo_e_com_data_de_criacao(sessao):
    usuario = criar_usuario()
    sessao.add(usuario)
    sessao.commit()

    assert usuario.id is not None
    assert usuario.ativo is True
    assert usuario.criado_em is not None


def test_data_de_criacao_volta_do_banco_em_utc(sessao):
    sessao.add(criar_usuario())
    sessao.commit()
    sessao.expire_all()  # força ler de novo do banco, e não da memória

    usuario = sessao.query(Usuario).one()

    # O SQLite não guarda o fuso; o tipo DataHoraUTC devolve marcado como UTC.
    assert usuario.criado_em.tzinfo == UTC
    assert datetime.now(UTC) - usuario.criado_em < timedelta(minutes=1)


def test_data_em_outro_fuso_e_convertida_para_utc(sessao):
    horario_de_brasilia = timezone(timedelta(hours=-3))
    usuario = criar_usuario()
    usuario.criado_em = datetime(2026, 3, 10, 21, 0, tzinfo=horario_de_brasilia)
    sessao.add(usuario)
    sessao.commit()
    sessao.expire_all()

    # 21h em Brasília = meia-noite do dia seguinte em UTC
    assert sessao.query(Usuario).one().criado_em == datetime(2026, 3, 11, 0, 0, tzinfo=UTC)


def test_recusa_data_sem_fuso_horario(sessao):
    usuario = criar_usuario()
    usuario.criado_em = datetime(2026, 3, 10, 21, 0)  # sem tzinfo: ambíguo
    sessao.add(usuario)

    with pytest.raises(StatementError, match="Data sem fuso horário"):
        sessao.commit()


def test_nao_permite_dois_usuarios_com_o_mesmo_nome_de_usuario(sessao):
    sessao.add(criar_usuario("joao"))
    sessao.commit()

    sessao.add(criar_usuario("joao"))
    with pytest.raises(IntegrityError):
        sessao.commit()


def test_id_de_usuario_apagado_nao_e_reaproveitado(sessao):
    # Se fosse reaproveitado, um cookie antigo do usuário apagado
    # passaria a valer para o usuário novo.
    primeiro = criar_usuario("primeiro")
    sessao.add(primeiro)
    sessao.commit()
    id_apagado = primeiro.id
    sessao.delete(primeiro)
    sessao.commit()

    novo = criar_usuario("novo")
    sessao.add(novo)
    sessao.commit()

    assert novo.id != id_apagado
