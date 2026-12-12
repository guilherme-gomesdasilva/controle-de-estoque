"""Schemas das consultas de estoque."""

from pydantic import BaseModel, ConfigDict, computed_field


class ItemEstoque(BaseModel):
    """Um produto visto pelo estoque: quanto há e quanto deveria haver."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    categoria: str
    codigo_interno: str
    estoque_atual: int
    estoque_minimo: int
    abaixo_do_minimo: bool

    @computed_field
    @property
    def falta_para_o_minimo(self) -> int:
        """Quantas unidades comprar para voltar ao mínimo (0 se já está ok)."""
        return max(0, self.estoque_minimo - self.estoque_atual)
