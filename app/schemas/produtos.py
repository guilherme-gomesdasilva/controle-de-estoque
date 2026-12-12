"""Schemas de produtos: o que a API aceita e o que devolve."""

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.tipos import Texto

# Limite de segurança para valores em dinheiro: R$ 10 milhões (em centavos).
# Evita números absurdos digitados por engano e estouro da coluna no banco.
VALOR_MAXIMO_CENTAVOS = 1_000_000_000
ESTOQUE_MINIMO_MAXIMO = 1_000_000

# Letras sem acento, números e os símbolos . _ - /  (sem espaços). Ex.: "CAB-001".
# Só caracteres comuns (ASCII): assim o tamanho não muda ao passar para maiúsculo.
# (Em Unicode, "ß" maiúsculo vira "SS": 30 caracteres poderiam virar 60.)
FORMATO_CODIGO_INTERNO = re.compile(r"[A-Za-z0-9._/-]+")
# Só os algarismos 0 a 9. (O isdigit() do Python aceitaria também "²" e outros.)
FORMATO_EAN = re.compile(r"[0-9]+")
# Tamanhos de código de barras aceitos: EAN-8, UPC-A (12), EAN-13 e GTIN-14.
TAMANHOS_EAN = (8, 12, 13, 14)


def digito_verificador_ean_correto(codigo: str) -> bool:
    """Confere o último dígito do código de barras (regra oficial GS1).

    O último dígito é calculado a partir dos outros. Isso pega a maioria dos
    erros de digitação (um número trocado, dois números invertidos).
    Conta: da direita para a esquerda, sem o último dígito, multiplica os
    dígitos alternadamente por 3 e por 1 e soma. O dígito verificador é o
    que falta para a soma chegar no próximo múltiplo de 10.
    """
    corpo, digito_informado = codigo[:-1], int(codigo[-1])
    soma = sum(
        int(digito) * (3 if posicao % 2 == 0 else 1)
        for posicao, digito in enumerate(reversed(corpo))
    )
    return (10 - soma % 10) % 10 == digito_informado


class ProdutoEntrada(BaseModel):
    """Campos que quem usa preenche ao cadastrar ou editar um produto."""

    model_config = ConfigDict(
        str_strip_whitespace=True,  # tira espaços das pontas de todos os textos
        extra="forbid",  # recusa campos desconhecidos (ex.: tentar mandar estoque_atual)
    )

    nome: Texto = Field(min_length=1, max_length=120)
    categoria: Texto = Field(min_length=1, max_length=60)
    codigo_interno: str = Field(min_length=1, max_length=30)
    ean: str | None = Field(default=None, max_length=14)
    # strict=True: aceita só número inteiro de verdade. Recusa "1250" (texto)
    # e 12.5 (com casas decimais): dinheiro vai sempre em centavos.
    custo_centavos: int = Field(strict=True, ge=0, le=VALOR_MAXIMO_CENTAVOS)
    preco_venda_centavos: int = Field(strict=True, ge=0, le=VALOR_MAXIMO_CENTAVOS)
    estoque_minimo: int = Field(strict=True, ge=0, le=ESTOQUE_MINIMO_MAXIMO)

    @field_validator("codigo_interno")
    @classmethod
    def validar_codigo_interno(cls, valor: str) -> str:
        if not FORMATO_CODIGO_INTERNO.fullmatch(valor):
            raise ValueError("use só letras sem acento, números e os símbolos . _ - / (sem espaços)")
        # Maiúsculo: "cab-001" e "CAB-001" são o mesmo código.
        return valor.upper()

    @field_validator("ean")
    @classmethod
    def validar_ean(cls, valor: str | None) -> str | None:
        if not valor:  # vazio ou não informado: produto sem código de barras
            return None
        if not FORMATO_EAN.fullmatch(valor) or len(valor) not in TAMANHOS_EAN:
            raise ValueError("o código de barras deve ter 8, 12, 13 ou 14 números")
        if not digito_verificador_ean_correto(valor):
            raise ValueError("código de barras inválido (o último dígito não confere)")
        return valor


class ProdutoCriacao(ProdutoEntrada):
    """Cadastro de produto. Todo produto novo começa ativo e com estoque zero."""


class ProdutoAtualizacao(ProdutoEntrada):
    """Edição de produto: os mesmos campos do cadastro, mais o ativo.

    O estoque atual NÃO está aqui: ele só muda por movimentações.
    """

    ativo: bool = Field(strict=True)


class ProdutoSaida(BaseModel):
    """Produto como a API devolve."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    nome: str
    categoria: str
    codigo_interno: str
    ean: str | None
    custo_centavos: int
    preco_venda_centavos: int
    estoque_minimo: int
    estoque_atual: int
    abaixo_do_minimo: bool
    ativo: bool
    criado_em: datetime
    atualizado_em: datetime
