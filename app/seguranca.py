"""Segurança: hash de senhas e token de sessão (login).

## Senhas
O que é um hash? É uma "impressão digital" da senha, calculada de um jeito que
não dá para desfazer. Guardamos só o hash. No login, calculamos o hash da senha
digitada e comparamos.

Se alguém roubar o banco, não lê as senhas diretamente, mas ainda pode tentar
adivinhá-las: calcular o hash de palpites e comparar. Por isso usamos o Argon2
(via pwdlib), algoritmo recomendado atualmente:
- ele é lento e gasta memória de propósito, o que deixa cada palpite caro
  (testar milhões de senhas fica inviável; senhas fracas ainda são um risco);
- ele usa um "sal" aleatório, guardado dentro do próprio hash: a mesma senha
  gera um hash diferente a cada vez, e o sal é lido de volta na verificação.

## Token de sessão
Depois do login, o servidor entrega um token JWT: um texto com o id do usuário
e a validade, assinado com a SECRET_KEY. Ninguém consegue alterar o token sem
invalidar a assinatura. O token vai num cookie que o JavaScript não consegue ler.

O token também diz para qual site vale ("aud"): o sistema de verdade ou a
demonstração. Assim, um login da demonstração nunca vale no sistema de
verdade, nem se os dois sites, por engano, usarem a mesma SECRET_KEY (lá, o
visitante teria o mesmo número de usuário de alguém real).
"""

from datetime import timedelta

import jwt
from pwdlib import PasswordHash

from app.config import obter_configuracoes
from app.models.tipos import agora_utc

_hasher = PasswordHash.recommended()  # Argon2id com parâmetros recomendados

ALGORITMO_TOKEN = "HS256"
# Um turno de trabalho. Depois disso, é preciso entrar de novo.
DURACAO_SESSAO = timedelta(hours=8)


def _site_do_token() -> str:
    return "demonstracao" if obter_configuracoes().modo_demo else "sistema"


def gerar_hash_senha(senha: str) -> str:
    """Gera o hash que será guardado no banco no lugar da senha."""
    return _hasher.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Confere se a senha digitada corresponde ao hash guardado."""
    return _hasher.verify(senha, senha_hash)


def criar_token_sessao(usuario_id: int) -> str:
    """Cria o token assinado que identifica o usuário logado."""
    agora = agora_utc()
    conteudo = {
        "sub": str(usuario_id),  # "sub" (subject): de quem é o token
        "iat": agora,  # "issued at": quando foi criado
        "exp": agora + DURACAO_SESSAO,  # "expiration": até quando vale
        "aud": _site_do_token(),  # "audience": para qual site vale
    }
    return jwt.encode(conteudo, obter_configuracoes().secret_key, algorithm=ALGORITMO_TOKEN)


def ler_token_sessao(token: str) -> int | None:
    """Devolve o id do usuário se o token for válido; senão, None.

    Inválido = assinatura errada (token alterado ou de outra chave), vencido,
    feito para o outro site (demonstração x sistema) ou em formato estranho.
    """
    try:
        conteudo = jwt.decode(
            token,
            obter_configuracoes().secret_key,
            algorithms=[ALGORITMO_TOKEN],  # aceita só o algoritmo que nós usamos
            audience=_site_do_token(),  # recusa token feito para o outro site
            options={"require": ["sub", "exp", "aud"]},
        )
        return int(conteudo["sub"])
    except (jwt.InvalidTokenError, ValueError):
        return None
