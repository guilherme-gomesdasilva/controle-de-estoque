"""Rota de saúde: responde se a aplicação está no ar.

Serve para você (ou um serviço de hospedagem) conferir rapidamente
se o servidor está funcionando, sem precisar fazer login.
"""

from fastapi import APIRouter

router = APIRouter(tags=["saúde"])


@router.get("/saude")
def verificar_saude() -> dict[str, bool]:
    """Responde {"ok": true} quando a aplicação está funcionando."""
    return {"ok": True}
