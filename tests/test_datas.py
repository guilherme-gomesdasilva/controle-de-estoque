"""Testes da conversão de dias da loja (Brasília) para UTC (app/datas.py)."""

from datetime import UTC, date, datetime

from app.datas import fim_do_dia_em_utc, inicio_do_dia_em_utc


def test_dia_em_brasilia_comeca_as_3h_em_utc():
    assert inicio_do_dia_em_utc(date(2026, 3, 10)) == datetime(2026, 3, 10, 3, 0, tzinfo=UTC)


def test_fim_do_dia_e_a_meia_noite_do_dia_seguinte():
    assert fim_do_dia_em_utc(date(2026, 3, 10)) == datetime(2026, 3, 11, 3, 0, tzinfo=UTC)


def test_virada_do_mes_e_do_ano():
    assert fim_do_dia_em_utc(date(2026, 12, 31)) == datetime(2027, 1, 1, 3, 0, tzinfo=UTC)
