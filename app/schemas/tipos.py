"""Tipos de campo reaproveitados pelos schemas."""

import re
from datetime import date
from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints


def _recusar_caractere_nulo(valor: str) -> str:
    # O caractere nulo (\x00) é invisível e o PostgreSQL não aceita gravá-lo
    # nem procurá-lo em textos: sem esta checagem, a API responderia erro 500.
    if "\x00" in valor:
        raise ValueError("contém um caractere inválido")
    return valor


# Use Texto no lugar de str em tudo que vem de quem usa a API (corpo ou filtros).
Texto = Annotated[str, AfterValidator(_recusar_caractere_nulo)]


def texto_com_limite(maximo: int):
    """Texto (sem caractere nulo) com no máximo `maximo` caracteres.

    Use em campos opcionais, como `observacao: texto_com_limite(500) | None = None`.
    (Em campos opcionais, um Field(max_length=...) solto daria uma mensagem de
    erro genérica; aqui o limite fica no próprio texto.)
    """
    return Annotated[str, StringConstraints(max_length=maximo), AfterValidator(_recusar_caractere_nulo)]


# --- Ids -----------------------------------------------------------------

# Maior número que cabe numa coluna INTEGER do PostgreSQL. Um id maior que isso
# não existe, e mandá-lo ao banco daria erro 500. Recusamos antes, com 422.
ID_MAXIMO = 2_147_483_647
Id = Annotated[int, Field(strict=True, ge=1, le=ID_MAXIMO)]


# --- Datas ---------------------------------------------------------------

# Faixa de datas aceitas nos filtros. Fora disso, ou é erro de digitação, ou
# daria problema nas contas (o "dia seguinte" de 31/12/9999 não existe).
DATA_MINIMA = date(2000, 1, 1)
DATA_MAXIMA = date(2100, 12, 31)
FORMATO_DATA = re.compile(r"\d{4}-\d{2}-\d{2}")
MENSAGEM_DATA = "deve ser uma data válida no formato AAAA-MM-DD, entre 2000-01-01 e 2100-12-31"


def _converter_data(valor: str) -> date:
    # Exigimos exatamente AAAA-MM-DD. Sem isto, o Pydantic aceitaria também
    # "0" (virava 1970-01-01) e "2026-03-10T00:00:00", aplicando um filtro
    # diferente do que a pessoa pensou, sem avisar.
    if not FORMATO_DATA.fullmatch(valor):
        raise ValueError(MENSAGEM_DATA)
    try:
        data = date.fromisoformat(valor)  # recusa datas que não existem, como 2026-02-30
    except ValueError:
        raise ValueError(MENSAGEM_DATA) from None
    if not DATA_MINIMA <= data <= DATA_MAXIMA:
        raise ValueError(MENSAGEM_DATA)
    return data


# Recebe o texto "AAAA-MM-DD" e entrega um date já conferido.
Data = Annotated[str, AfterValidator(_converter_data)]
