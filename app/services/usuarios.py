"""Regras de negócio dos usuários."""

import re

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Usuario
from app.seguranca import gerar_hash_senha, verificar_senha

# Letras minúsculas sem acento, números, ponto, hífen e sublinhado. Sem espaços.
FORMATO_NOME_USUARIO = re.compile(r"[a-z0-9._-]{3,50}")
TAMANHO_MINIMO_SENHA = 8
# O Argon2 aceita senhas longas, mas um limite evita que alguém mande um texto
# gigante só para deixar o servidor lento calculando o hash.
TAMANHO_MAXIMO_SENHA = 128


class UsuarioInvalido(ValueError):
    """Erro com mensagem em português, pronta para mostrar para quem usa."""


class LoginRecusado(Exception):
    """Login não autorizado. A mensagem é em português, pronta para mostrar."""


# A mesma mensagem para "usuário não existe" e "senha errada": assim ninguém
# descobre quais logins existem tentando nomes ao acaso.
MENSAGEM_LOGIN_INVALIDO = "Usuário ou senha incorretos."
MENSAGEM_USUARIO_DESATIVADO = "Este usuário está desativado. Fale com o responsável pelo sistema."

# Hash de uma senha qualquer, usado quando o login não existe (veja autenticar).
_HASH_DE_MENTIRA = gerar_hash_senha("senha-que-ninguem-usa")


def normalizar_nome_usuario(nome_usuario: str) -> str:
    """Tira espaços das pontas e deixa minúsculo: "Maria " e "maria" são o mesmo login."""
    return nome_usuario.strip().lower()


def criar_usuario(sessao: Session, nome_usuario: str, nome: str, senha: str) -> Usuario:
    """Valida os dados, guarda o usuário com o hash da senha e devolve o usuário criado."""
    nome_usuario = normalizar_nome_usuario(nome_usuario)
    nome = nome.strip()

    if not FORMATO_NOME_USUARIO.fullmatch(nome_usuario):
        raise UsuarioInvalido(
            "O nome de usuário deve ter de 3 a 50 caracteres, usando só letras sem acento, "
            "números, ponto (.), hífen (-) ou sublinhado (_), sem espaços."
        )
    if not nome:
        raise UsuarioInvalido("Informe o nome da pessoa.")
    if len(nome) > 100:
        raise UsuarioInvalido("O nome pode ter no máximo 100 caracteres.")
    if len(senha) < TAMANHO_MINIMO_SENHA:
        raise UsuarioInvalido(f"A senha deve ter pelo menos {TAMANHO_MINIMO_SENHA} caracteres.")
    if len(senha) > TAMANHO_MAXIMO_SENHA:
        raise UsuarioInvalido(f"A senha pode ter no máximo {TAMANHO_MAXIMO_SENHA} caracteres.")

    mensagem_repetido = f"Já existe um usuário chamado '{nome_usuario}'."
    if nome_usuario_em_uso(sessao, nome_usuario):
        raise UsuarioInvalido(mensagem_repetido)

    usuario = Usuario(nome_usuario=nome_usuario, nome=nome, senha_hash=gerar_hash_senha(senha))
    sessao.add(usuario)
    try:
        sessao.commit()
    except IntegrityError:
        # Raro: duas pessoas criando o mesmo login ao mesmo tempo. As duas passam
        # pela verificação acima, mas a regra de "único" do banco barra a segunda.
        # "from None" descarta o erro original, que traz o hash da senha.
        sessao.rollback()
        raise UsuarioInvalido(mensagem_repetido) from None
    return usuario


def nome_usuario_em_uso(sessao: Session, nome_usuario: str) -> bool:
    """Diz se já existe um usuário com este login."""
    return sessao.scalar(select(Usuario.id).where(Usuario.nome_usuario == nome_usuario)) is not None


def autenticar(sessao: Session, nome_usuario: str, senha: str) -> Usuario:
    """Confere login e senha. Devolve o usuário ou levanta LoginRecusado."""
    usuario = sessao.scalar(
        select(Usuario).where(Usuario.nome_usuario == normalizar_nome_usuario(nome_usuario))
    )

    if usuario is None:
        # Verifica contra um hash qualquer mesmo assim. Sem isto, a resposta para
        # um login inexistente sairia mais rápida (o Argon2 é lento de propósito),
        # e medir o tempo revelaria quais logins existem.
        verificar_senha(senha, _HASH_DE_MENTIRA)
        raise LoginRecusado(MENSAGEM_LOGIN_INVALIDO)

    if not verificar_senha(senha, usuario.senha_hash):
        raise LoginRecusado(MENSAGEM_LOGIN_INVALIDO)

    # Só avisamos que está desativado para quem acertou a senha.
    if not usuario.ativo:
        raise LoginRecusado(MENSAGEM_USUARIO_DESATIVADO)

    return usuario
