"""Dependências do FastAPI usadas por várias rotas.

Uma dependência é uma função que o FastAPI roda antes da rota. Uma rota que
recebe `usuario: Usuario = Depends(usuario_atual)` só roda se houver alguém
logado; senão, a resposta já é 401 com a mensagem em português.
"""

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Usuario
from app.seguranca import ler_token_sessao

NOME_COOKIE_SESSAO = "estoque_sessao"


def usuario_atual(request: Request, sessao: Session = Depends(get_db)) -> Usuario:
    """Devolve o usuário logado, ou responde 401 se não houver login válido."""
    nao_autorizado = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Faça login para continuar.",
    )

    token = request.cookies.get(NOME_COOKIE_SESSAO)
    if not token:
        raise nao_autorizado

    usuario_id = ler_token_sessao(token)
    if usuario_id is None:  # token alterado, vencido ou inválido
        raise nao_autorizado

    usuario = sessao.get(Usuario, usuario_id)
    # Usuário apagado ou desativado depois do login perde o acesso na hora.
    if usuario is None or not usuario.ativo:
        raise nao_autorizado

    return usuario
