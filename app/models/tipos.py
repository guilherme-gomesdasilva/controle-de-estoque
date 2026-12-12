"""Tipos de coluna próprios do projeto."""

from datetime import UTC, datetime

from sqlalchemy import DateTime
from sqlalchemy.types import TypeDecorator


def agora_utc() -> datetime:
    """Data e hora atual em UTC (com o fuso horário junto)."""
    return datetime.now(UTC)


class DataHoraUTC(TypeDecorator):
    """Data e hora sempre em UTC, tanto no SQLite quanto no PostgreSQL.

    Por quê? O PostgreSQL guarda o fuso horário, mas o SQLite não: ele devolve
    a data "sem fuso", e aí não dá para saber se era horário de Brasília ou UTC.
    Este tipo resolve isso:
    - ao salvar: recusa datas sem fuso e converte tudo para UTC;
    - ao ler: devolve sempre uma data marcada como UTC.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, valor: datetime | None, _dialeto) -> datetime | None:
        if valor is None:
            return None
        if valor.tzinfo is None:
            raise ValueError("Data sem fuso horário. Use datetime.now(UTC) ou agora_utc().")
        return valor.astimezone(UTC)

    def process_result_value(self, valor: datetime | None, _dialeto) -> datetime | None:
        if valor is None:
            return None
        if valor.tzinfo is None:  # caso do SQLite
            return valor.replace(tzinfo=UTC)
        return valor.astimezone(UTC)


def exigir_inteiro(campo: str, valor: object) -> int:
    """Recusa o que não for número inteiro (usado nos campos de dinheiro e estoque).

    Por quê? O SQLite aceitaria gravar 1.5 numa coluna de inteiros
    ("um centavo e meio", "meia unidade"). O PostgreSQL recusaria,
    mas é melhor barrar antes, igual para os dois bancos.
    """
    # bool é um tipo de int no Python (True vale 1), por isso a recusa explícita.
    if not isinstance(valor, int) or isinstance(valor, bool):
        raise TypeError(f"{campo} deve ser um número inteiro (dinheiro em centavos, estoque em unidades).")
    return valor
