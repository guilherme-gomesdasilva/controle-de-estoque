"""Rotas de login, logout e "quem sou eu"."""

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.config import obter_configuracoes
from app.database import get_db
from app.dependencias import NOME_COOKIE_SESSAO, usuario_atual
from app.models import Usuario
from app.schemas.auth import LoginEntrada, UsuarioSaida
from app.seguranca import DURACAO_SESSAO, criar_token_sessao
from app.services.usuarios import LoginRecusado, autenticar

router = APIRouter(prefix="/api/auth", tags=["login"])


@router.post("/login")
def login(dados: LoginEntrada, response: Response, sessao: Session = Depends(get_db)) -> UsuarioSaida:
    """Confere usuário e senha e, se estiverem certos, grava o cookie de sessão."""
    try:
        usuario = autenticar(sessao, dados.nome_usuario, dados.senha)
    except LoginRecusado as erro:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(erro)) from None

    gravar_cookie_de_sessao(response, usuario)
    return UsuarioSaida.model_validate(usuario)


def gravar_cookie_de_sessao(response: Response, usuario: Usuario) -> None:
    """Deixa o usuário logado (usado também pela entrada de visitante da demonstração)."""
    response.set_cookie(
        key=NOME_COOKIE_SESSAO,
        value=criar_token_sessao(usuario.id),
        max_age=int(DURACAO_SESSAO.total_seconds()),
        httponly=True,  # o JavaScript da página não consegue ler o cookie
        samesite="strict",  # o navegador não envia o cookie em pedidos vindos de outros sites
        secure=obter_configuracoes().cookie_seguro,  # só por HTTPS
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    """Apaga o cookie de sessão. Funciona mesmo para quem já não está logado."""
    response.delete_cookie(
        key=NOME_COOKIE_SESSAO,
        httponly=True,
        samesite="strict",
        secure=obter_configuracoes().cookie_seguro,
    )


@router.get("/eu")
def quem_sou_eu(usuario: Usuario = Depends(usuario_atual)) -> UsuarioSaida:
    """Devolve os dados do usuário logado (o frontend usa para saber se há login)."""
    return UsuarioSaida.model_validate(usuario)
