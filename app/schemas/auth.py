"""Schemas do login."""

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.tipos import Texto


class LoginEntrada(BaseModel):
    """O que a tela de login envia."""

    # Limites de tamanho: recusam textos gigantes antes de calcular o hash.
    nome_usuario: Texto = Field(min_length=1, max_length=50)
    senha: str = Field(min_length=1, max_length=128)


class UsuarioSaida(BaseModel):
    """Dados do usuário que a API devolve. O hash da senha fica de fora."""

    # Permite criar este schema direto a partir do model Usuario.
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome_usuario: str
    nome: str
