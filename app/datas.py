"""Datas e fuso horário da loja.

No banco, tudo fica em UTC (o horário "universal"). Mas quando quem usa diz
"o dia 10/03" ou "o mês de março", quer dizer no horário de Brasília. As
funções daqui fazem essa conversão, para filtros e relatórios.

Exemplo: o dia 10/03 em Brasília vai de 10/03 03:00 UTC até 11/03 03:00 UTC.
"""

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

FUSO_DA_LOJA = ZoneInfo("America/Sao_Paulo")


def inicio_do_dia_em_utc(dia: date) -> datetime:
    """Meia-noite do dia (no horário da loja), convertida para UTC."""
    return datetime.combine(dia, time.min, tzinfo=FUSO_DA_LOJA).astimezone(UTC)


def fim_do_dia_em_utc(dia: date) -> datetime:
    """Meia-noite do dia SEGUINTE (horário da loja), em UTC.

    Use com "<" (menor que): assim o dia inteiro entra, até o último instante.
    """
    return inicio_do_dia_em_utc(dia + timedelta(days=1))
