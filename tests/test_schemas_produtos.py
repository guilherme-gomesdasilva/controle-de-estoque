"""Testes da conferência do código de barras (dígito verificador)."""

import pytest

from app.schemas.produtos import digito_verificador_ean_correto


@pytest.mark.parametrize(
    "codigo",
    [
        "73513537",  # EAN-8
        "036000291452",  # UPC-A (12 dígitos)
        "4006381333931",  # EAN-13
        "7894900011517",  # EAN-13 brasileiro (prefixo 789)
        "17894900011514",  # GTIN-14
    ],
)
def test_aceita_codigos_de_barras_validos(codigo):
    assert digito_verificador_ean_correto(codigo) is True


@pytest.mark.parametrize(
    "codigo",
    [
        "4006381333932",  # último dígito errado
        "4006381333913",  # dois dígitos invertidos (erro comum de digitação)
    ],
)
def test_recusa_codigos_de_barras_com_erro_de_digitacao(codigo):
    assert digito_verificador_ean_correto(codigo) is False
