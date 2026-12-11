"""Site de demonstração: dados de exemplo e a conta de visitante.

Só é usado com MODO_DEMO=true (veja app/config.py). O site de demonstração
roda separado do site de verdade, com um banco SQLite temporário: quando o
servidor reinicia (no plano grátis do Render, ele "dorme" sem uso e acorda
no próximo acesso), o banco nasce vazio e recebe de novo os dados abaixo.
Assim a demonstração volta ao início sozinha, sem apagar nada à força
(movimentações nunca são apagadas, nem aqui).

Os dados passam pelas mesmas regras do sistema (cadastro de produto e
registro de movimentação), então o estoque de exemplo é sempre coerente.
"""

import secrets
from datetime import datetime, time, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.datas import FUSO_DA_LOJA
from app.models import Usuario
from app.models.tipos import agora_utc
from app.schemas.produtos import ProdutoCriacao
from app.services.movimentacoes import registrar_movimentacao
from app.services.produtos import criar_produto
from app.services.usuarios import criar_usuario

NOME_USUARIO_VISITANTE = "visitante"

# nome, categoria, código interno, EAN, custo, preço de venda (centavos), estoque mínimo
PRODUTOS = [
    ("Cabo USB-C 1m", "Cabos", "CAB-001", "7891234567895", 850, 1990, 10),
    ("Cabo Lightning 1m", "Cabos", "CAB-002", None, 1200, 2990, 8),
    ("Carregador USB-C 20W", "Carregadores", "CAR-020", None, 3500, 7990, 4),
    ("Carregador veicular duplo", "Carregadores", "CAR-030", None, 2200, 4990, 3),
    ("Fone Bluetooth TWS", "Áudio", "FON-001", None, 6000, 12990, 3),
    ("Película de vidro iPhone 13", "Películas", "PEL-013", None, 300, 2500, 15),
    ("Película de vidro Galaxy A54", "Películas", "PEL-054", None, 300, 2500, 15),
    ("Capinha silicone iPhone 13", "Capinhas", "CAP-013", None, 900, 3990, 6),
    ("Mouse sem fio", "Periféricos", "MOU-001", None, 2500, 5990, 3),
    ("Bateria Galaxy A32 (troca)", "Peças", "BAT-A32", None, 4500, 14990, 2),
]

# Quantos dias antes de ontem, hora (no horário da loja), código, tipo,
# quantidade e o resto. Em ordem do mais antigo para o mais novo: o estoque
# de cada movimentação é calculado nessa ordem.
MOVIMENTACOES = [
    (9, time(9, 5), "CAB-001", "entrada", 30, {}),
    (9, time(9, 20), "CAB-002", "entrada", 15, {}),
    (9, time(10, 0), "CAR-020", "entrada", 10, {}),
    (9, time(10, 15), "CAR-030", "entrada", 6, {}),
    (9, time(11, 0), "FON-001", "entrada", 8, {}),
    (9, time(11, 10), "PEL-013", "entrada", 40, {}),
    (9, time(11, 25), "PEL-054", "entrada", 30, {}),
    (9, time(12, 0), "CAP-013", "entrada", 12, {}),
    (9, time(12, 10), "MOU-001", "entrada", 6, {}),
    (9, time(14, 30), "BAT-A32", "entrada", 3, {}),
    (8, time(15, 14), "CAB-001", "saida", 4, {}),
    (7, time(10, 21), "PEL-013", "saida", 6, {}),
    (7, time(16, 40), "PEL-013", "perda", 2, {"motivo_perda": "quebra", "observacao": "Trincou na aplicação"}),
    (6, time(11, 28), "CAR-020", "saida", 3, {}),
    (5, time(14, 35), "FON-001", "saida", 2, {}),
    (5, time(17, 5), "BAT-A32", "saida", 2, {"observacao": "OS 1482 - troca de bateria"}),
    (4, time(10, 42), "CAB-002", "saida", 5, {}),
    (2, time(9, 56), "MOU-001", "perda", 1, {"motivo_perda": "defeito", "observacao": "Não liga - devolvido ao fornecedor"}),
    (2, time(15, 3), "CAB-001", "saida", 9, {}),
    (1, time(11, 3), "CAP-013", "saida", 7, {}),
    (1, time(18, 12), "CAR-020", "saida", 5, {}),
    (0, time(8, 30), "CAB-002", "ajuste", -1, {"observacao": "Contagem do estoque: 1 a menos"}),
    (0, time(10, 10), "PEL-054", "saida", 8, {}),
    (0, time(13, 45), "FON-001", "saida", 3, {}),
    (0, time(16, 20), "CAB-001", "saida", 12, {}),
    (0, time(18, 0), "CAR-030", "saida", 3, {}),
]


def preencher_demonstracao(sessao: Session, agora: datetime | None = None) -> bool:
    """Coloca os dados de exemplo num banco vazio. Devolve True se preencheu.

    Banco com qualquer usuário já cadastrado não é tocado: isso evita
    misturar exemplos com dados de verdade e não duplica nada se o servidor
    iniciar duas vezes com o mesmo banco.
    """
    if sessao.scalar(select(func.count()).select_from(Usuario)) > 0:
        return False

    # Senha aleatória que ninguém conhece: o visitante entra só pelo botão
    # da demonstração, nunca com usuário e senha.
    visitante = criar_usuario(sessao, NOME_USUARIO_VISITANTE, "Visitante", secrets.token_urlsafe(32))

    ids = {}
    for nome, categoria, codigo, ean, custo, preco, minimo in PRODUTOS:
        dados = ProdutoCriacao(
            nome=nome,
            categoria=categoria,
            codigo_interno=codigo,
            ean=ean,
            custo_centavos=custo,
            preco_venda_centavos=preco,
            estoque_minimo=minimo,
        )
        ids[codigo] = criar_produto(sessao, dados).id

    # Datas a partir de ontem para trás: tudo fica no passado, seja qual for
    # a hora em que o servidor iniciar.
    ontem = (agora or agora_utc()).astimezone(FUSO_DA_LOJA).date() - timedelta(days=1)
    for dias_antes, hora, codigo, tipo, quantidade, extras in MOVIMENTACOES:
        quando = datetime.combine(ontem - timedelta(days=dias_antes), hora, tzinfo=FUSO_DA_LOJA)
        registrar_movimentacao(sessao, visitante, ids[codigo], tipo, quantidade, criado_em=quando, **extras)
    return True


def obter_visitante(sessao: Session) -> Usuario | None:
    """A conta de visitante, ou None se a demonstração ainda não foi preenchida."""
    return sessao.scalar(
        select(Usuario).where(Usuario.nome_usuario == NOME_USUARIO_VISITANTE, Usuario.ativo.is_(True))
    )
