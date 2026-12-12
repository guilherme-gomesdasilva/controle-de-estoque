"""Tipos de campo reaproveitados pelos schemas."""

from typing import Annotated

from pydantic import AfterValidator


def _recusar_caractere_nulo(valor: str) -> str:
    # O caractere nulo (\x00) é invisível e o PostgreSQL não aceita gravá-lo
    # nem procurá-lo em textos: sem esta checagem, a API responderia erro 500.
    if "\x00" in valor:
        raise ValueError("contém um caractere inválido")
    return valor


# Use Texto no lugar de str em tudo que vem de quem usa a API (corpo ou filtros).
Texto = Annotated[str, AfterValidator(_recusar_caractere_nulo)]
