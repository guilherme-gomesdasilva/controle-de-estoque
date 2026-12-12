"""Schemas de movimentações: o que a API aceita e o que devolve."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models import MotivoPerda, TipoMovimentacao
from app.schemas.tipos import Id, texto_com_limite


class MovimentacaoEntrada(BaseModel):
    """O que a tela envia para registrar uma movimentação.

    Quem fez e quando NÃO vêm daqui: o servidor usa o usuário logado e o
    relógio dele (assim ninguém registra em nome de outro ou com data falsa).
    As regras (motivo na perda, observação no ajuste, estoque suficiente...)
    são conferidas no serviço.
    """

    model_config = ConfigDict(extra="forbid")

    produto_id: Id
    tipo: TipoMovimentacao
    # Entrada, saída e perda: quantidade positiva. Ajuste: +3 aumenta, -3 diminui.
    quantidade: int = Field(strict=True)
    motivo_perda: MotivoPerda | None = None
    observacao: texto_com_limite(500) | None = None
    movimentacao_corrigida_id: Id | None = None


class ProdutoResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    codigo_interno: str


class UsuarioResumo(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str


class MovimentacaoSaida(BaseModel):
    """Movimentação como a API devolve (com o nome do produto e de quem fez)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    produto: ProdutoResumo
    tipo: TipoMovimentacao
    quantidade: int
    motivo_perda: MotivoPerda | None
    observacao: str | None
    movimentacao_corrigida_id: int | None
    custo_unitario_centavos: int
    preco_unitario_centavos: int
    estoque_apos: int
    usuario: UsuarioResumo
    criado_em: datetime


class PaginaDeMovimentacoes(BaseModel):
    """Uma página do histórico, mais o total (para a tela montar a paginação)."""

    itens: list[MovimentacaoSaida]
    total: int
    pagina: int
    por_pagina: int
