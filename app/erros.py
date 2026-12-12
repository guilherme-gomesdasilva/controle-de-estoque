"""Mensagens de erro de validação em português.

Quando a requisição chega com dados errados (campo faltando, texto longo
demais...), o FastAPI responde 422 com mensagens em inglês. Aqui traduzimos
para o mesmo formato das outras respostas de erro: {"detail": "mensagem"}.
A lista completa, campo por campo, vai em "erros" (útil para o frontend).
"""

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# Tipos de erro mais comuns do Pydantic e a tradução de cada um.
# As chaves entre {} são preenchidas com os detalhes do erro.
TRADUCOES = {
    "missing": "campo obrigatório",
    "string_type": "deve ser um texto",
    "string_too_short": "deve ter pelo menos {min_length} caractere(s)",
    "string_too_long": "deve ter no máximo {max_length} caracteres",
    "int_type": "deve ser um número inteiro",
    "int_parsing": "deve ser um número inteiro",
    "bool_type": "deve ser verdadeiro ou falso",
    "bool_parsing": "deve ser verdadeiro ou falso",
    "greater_than_equal": "deve ser maior ou igual a {ge}",
    "less_than_equal": "deve ser menor ou igual a {le}",
    "json_invalid": "o corpo da requisição não é um JSON válido",
    "model_attributes_type": "formato inválido",
    "extra_forbidden": "campo não permitido",
    "enum": "use um destes valores: {expected}",
    "date_parsing": "deve ser uma data no formato AAAA-MM-DD",
    "date_from_datetime_parsing": "deve ser uma data no formato AAAA-MM-DD",
    "date_type": "deve ser uma data no formato AAAA-MM-DD",
    "greater_than": "deve ser maior que {gt}",
}


def traduzir_erro(erro: dict) -> dict:
    """Transforma um erro do Pydantic em {"campo": ..., "mensagem": ...} em português."""
    # "loc" diz onde está o erro, ex.: ("body", "senha"). O primeiro item é a
    # origem (body, query...), então o nome do campo é o resto.
    campo = ".".join(str(parte) for parte in erro["loc"][1:]) or "requisição"
    if erro["type"] == "value_error":
        # Erro levantado pelos nossos validadores: a mensagem já está em português.
        mensagem = str(erro["ctx"]["error"])
    else:
        modelo = TRADUCOES.get(erro["type"], "valor inválido")
        detalhes = dict(erro.get("ctx", {}))
        if "expected" in detalhes:  # lista de valores aceitos, que vem em inglês ("a or b")
            detalhes["expected"] = str(detalhes["expected"]).replace(" or ", " ou ")
        mensagem = modelo.format(**detalhes)
    return {"campo": campo, "mensagem": mensagem}


async def tratar_erro_de_validacao(_request: Request, excecao: RequestValidationError) -> JSONResponse:
    erros = [traduzir_erro(erro) for erro in excecao.errors()]
    resumo = "; ".join(f"{erro['campo']}: {erro['mensagem']}" for erro in erros)
    return JSONResponse(
        status_code=422,
        content={"detail": f"Dados inválidos. {resumo}.", "erros": erros},
    )
