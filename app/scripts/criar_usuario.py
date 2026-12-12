"""Cria um usuário pelo terminal.

Uso (com o .venv ativado, na pasta do projeto):
    python -m app.scripts.criar_usuario

Por que um script e não uma tela de cadastro? Na versão 1 não existe tela de
administração. Deixar qualquer um se cadastrar pela internet seria inseguro.
Quem tem acesso ao servidor cria os usuários por aqui.

A senha é digitada com getpass: ela não aparece na tela enquanto você digita.
"""

import warnings
from collections.abc import Callable
from getpass import GetPassWarning, getpass

from sqlalchemy import URL, select
from sqlalchemy.exc import OperationalError, ProgrammingError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import SessionLocal, engine
from app.models import Usuario
from app.services.usuarios import UsuarioInvalido, criar_usuario


def ler_senha_escondida(pergunta: str) -> str:
    """Lê a senha sem mostrar na tela.

    Se o terminal não conseguir esconder o que é digitado, o getpass mostraria
    a senha e só daria um aviso (GetPassWarning). Aqui transformamos esse aviso
    em erro, para a senha nunca aparecer.
    """
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        return getpass(pergunta)


def descrever_banco(url: URL) -> str:
    """Diz qual banco está em uso sem mostrar usuário, senha ou outros parâmetros."""
    descricao = f"{url.get_backend_name()}: {url.database or '(em memória)'}"
    if url.host:
        descricao += f" em {url.host}"
    return descricao


def executar(
    sessao: Session,
    ler_texto: Callable[[str], str] | None = None,
    ler_senha: Callable[[str], str] | None = None,
) -> int:
    """Pergunta os dados e cria o usuário. Devolve 0 se deu certo e 1 se deu erro.

    `ler_texto` e `ler_senha` podem ser trocados nos testes, para simular
    o que a pessoa digitaria. Sem eles, usa o teclado.
    """
    ler_texto = ler_texto or input
    ler_senha = ler_senha or ler_senha_escondida

    nome_usuario = ler_texto("Nome de usuário (login): ")
    nome = ler_texto("Nome completo: ")
    senha = ler_senha("Senha (não aparece ao digitar): ")
    confirmacao = ler_senha("Repita a senha: ")

    if senha != confirmacao:
        print("Erro: as senhas digitadas não são iguais. Nada foi criado.")
        return 1

    try:
        usuario = criar_usuario(sessao, nome_usuario, nome, senha)
    except UsuarioInvalido as erro:
        print(f"Erro: {erro} Nada foi criado.")
        return 1

    print(f"Usuário '{usuario.nome_usuario}' ({usuario.nome}) criado com sucesso.")
    return 0


def main() -> None:
    print(f"Banco: {descrever_banco(engine.url)}")
    # Nenhum erro abaixo imprime a exceção original: ela pode conter dados
    # sensíveis (por exemplo, o hash da senha nos parâmetros do INSERT).
    try:
        with SessionLocal() as sessao:
            # Confere se a tabela existe ANTES de pedir os dados,
            # para ninguém digitar tudo à toa.
            sessao.scalar(select(Usuario.id).limit(1))
            codigo = executar(sessao)
    except (OperationalError, ProgrammingError):
        # Acontece quando a tabela ainda não existe (ou o banco não está acessível).
        print(
            "Erro: não consegui acessar a tabela de usuários. Confira a DATABASE_URL "
            "e crie as tabelas com: alembic upgrade head"
        )
        codigo = 1
    except SQLAlchemyError:
        print("Erro: não foi possível gravar no banco de dados. Nada foi criado.")
        codigo = 1
    except GetPassWarning:
        print(
            "Erro: este terminal não consegue esconder a senha enquanto você digita. "
            "Rode o comando no PowerShell ou no Prompt de Comando do Windows."
        )
        codigo = 1
    except KeyboardInterrupt:  # Ctrl+C
        print("\nCancelado. Nada foi criado.")
        codigo = 1
    raise SystemExit(codigo)


if __name__ == "__main__":
    main()
