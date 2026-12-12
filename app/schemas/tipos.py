"""Tipos de campo reaproveitados pelos schemas."""

import re
from datetime import date
from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints


# Caracteres de controle invisíveis (códigos 0 a 31), menos tabulação (\t),
# quebra de linha (\n) e retorno (\r), que aparecem em textos de verdade.
# Por que recusar:
# - o caractere nulo (\x00): o PostgreSQL não aceita gravá-lo nem procurá-lo
#   (sem esta checagem, a API responderia erro 500);
# - os outros: ninguém os digita de propósito, e o Excel os proíbe (o
#   relatório do mês teria que trocá-los por "�").
CARACTERES_INVISIVEIS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _recusar_caracteres_invisiveis(valor: str) -> str:
    if CARACTERES_INVISIVEIS.search(valor):
        raise ValueError("contém um caractere inválido")
    return valor


# Use Texto no lugar de str em tudo que vem de quem usa a API (corpo ou filtros).
Texto = Annotated[str, AfterValidator(_recusar_caracteres_invisiveis)]


def texto_com_limite(maximo: int):
    """Texto (sem caracteres invisíveis) com no máximo `maximo` caracteres.

    Use em campos opcionais, como `observacao: texto_com_limite(500) | None = None`.
    (Em campos opcionais, um Field(max_length=...) solto daria uma mensagem de
    erro genérica; aqui o limite fica no próprio texto.)
    """
    return Annotated[str, StringConstraints(max_length=maximo), AfterValidator(_recusar_caracteres_invisiveis)]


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
