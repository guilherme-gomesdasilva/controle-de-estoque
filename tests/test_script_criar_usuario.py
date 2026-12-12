"""Testes do script de terminal (app/scripts/criar_usuario.py).

Em vez de digitar de verdade, passamos funções que devolvem respostas prontas,
na ordem em que o script pergunta.
"""

import warnings
from getpass import GetPassWarning

import pytest
from sqlalchemy import make_url
from sqlalchemy.orm import sessionmaker

from app.database import criar_engine
from app.models import Base, Usuario
from app.scripts import criar_usuario as script


def respostas(*textos: str):
    """Simula a pessoa digitando: cada chamada devolve a próxima resposta."""
    fila = iter(textos)
    return lambda _pergunta: next(fila)


def test_cria_o_usuario_com_as_respostas_digitadas(sessao, capsys):
    codigo = script.executar(
        sessao,
        ler_texto=respostas("maria", "Maria Silva"),
        ler_senha=respostas("senha-forte-123", "senha-forte-123"),
    )

    assert codigo == 0
    assert "Usuário 'maria' (Maria Silva) criado com sucesso." in capsys.readouterr().out
    assert sessao.query(Usuario).count() == 1


def test_nao_cria_quando_as_senhas_nao_conferem(sessao, capsys):
    codigo = script.executar(
        sessao,
        ler_texto=respostas("maria", "Maria Silva"),
        ler_senha=respostas("senha-forte-123", "senha-diferente"),
    )

    assert codigo == 1
    assert "as senhas digitadas não são iguais" in capsys.readouterr().out
    assert sessao.query(Usuario).count() == 0


def test_mostra_o_erro_de_validacao_em_portugues(sessao, capsys):
    codigo = script.executar(
        sessao,
        ler_texto=respostas("maria", "Maria Silva"),
        ler_senha=respostas("curta", "curta"),
    )

    assert codigo == 1
    assert "A senha deve ter pelo menos 8 caracteres" in capsys.readouterr().out


def test_avisa_para_rodar_as_migracoes_antes_de_pedir_os_dados(monkeypatch, capsys):
    banco_sem_tabelas = criar_engine("sqlite://")
    monkeypatch.setattr(script, "SessionLocal", sessionmaker(bind=banco_sem_tabelas))

    def nao_deveria_perguntar(_pergunta):
        raise AssertionError("O script pediu dados antes de conferir o banco.")

    monkeypatch.setattr("builtins.input", nao_deveria_perguntar)
    monkeypatch.setattr(script, "getpass", nao_deveria_perguntar)

    with pytest.raises(SystemExit) as saida:
        script.main()

    assert saida.value.code == 1
    assert "alembic upgrade head" in capsys.readouterr().out
    banco_sem_tabelas.dispose()


def test_descricao_do_banco_nao_mostra_credenciais():
    url = make_url("postgresql+psycopg://admin:senha123@db.exemplo.com:5432/estoque?password=outra")

    descricao = script.descrever_banco(url)

    assert descricao == "postgresql: estoque em db.exemplo.com"
    assert "senha123" not in descricao and "outra" not in descricao and "admin" not in descricao


def test_descricao_do_banco_sqlite():
    assert script.descrever_banco(make_url("sqlite:///./estoque.db")) == "sqlite: ./estoque.db"
    assert script.descrever_banco(make_url("sqlite://")) == "sqlite: (em memória)"


def test_recusa_quando_o_terminal_nao_consegue_esconder_a_senha(monkeypatch, capsys):
    banco = criar_engine("sqlite://")
    Base.metadata.create_all(banco)
    monkeypatch.setattr(script, "SessionLocal", sessionmaker(bind=banco))
    monkeypatch.setattr("builtins.input", respostas("maria", "Maria Silva"))

    def getpass_que_mostraria_a_senha(_pergunta):
        # É isto que o getpass faz quando não consegue esconder o que é digitado.
        warnings.warn("Can not control echo on the terminal.", GetPassWarning)
        return "senha-que-apareceu-na-tela"

    monkeypatch.setattr(script, "getpass", getpass_que_mostraria_a_senha)

    with pytest.raises(SystemExit) as saida:
        script.main()

    assert saida.value.code == 1
    assert "não consegue esconder a senha" in capsys.readouterr().out
    with sessionmaker(bind=banco)() as sessao:
        assert sessao.query(Usuario).count() == 0
    banco.dispose()
