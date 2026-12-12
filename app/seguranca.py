"""Segurança: hash e verificação de senhas.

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
"""

from pwdlib import PasswordHash

_hasher = PasswordHash.recommended()  # Argon2id com parâmetros recomendados


def gerar_hash_senha(senha: str) -> str:
    """Gera o hash que será guardado no banco no lugar da senha."""
    return _hasher.hash(senha)


def verificar_senha(senha: str, senha_hash: str) -> bool:
    """Confere se a senha digitada corresponde ao hash guardado."""
    return _hasher.verify(senha, senha_hash)
