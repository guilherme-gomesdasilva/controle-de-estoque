"""Dados de exemplo gravados direto no banco do servidor, antes de abrir a tela.

Preparar pela tela seria lento e misturaria o que o teste quer conferir com
o caminho até lá. Aqui os dados entram pelas mesmas regras do sistema (o
serviço de movimentações), só que sem passar pelo navegador.
"""

from sqlalchemy import select

from app.models import Produto, Usuario
from app.services.movimentacoes import registrar_movimentacao
from tests.navegador.apoio import USUARIA, Servidor


def criar_produto(servidor: Servidor, **campos) -> int:
    """Cria um produto (com valores padrão para o que não for informado) e devolve o id."""
    valores = {
        "nome": "Cabo USB-C 1m",
        "categoria": "Cabos",
        "codigo_interno": "CAB-001",
        "custo_centavos": 850,
        "preco_venda_centavos": 1990,
        "estoque_minimo": 5,
    } | campos
    with servidor.sessao() as sessao:
        produto = Produto(**valores)
        sessao.add(produto)
        sessao.commit()
        return produto.id


def registrar(servidor: Servidor, produto_id: int, tipo: str, quantidade: int, **outros) -> int:
    """Registra uma movimentação feita pela usuária "ana" e devolve o número dela."""
    with servidor.sessao() as sessao:
        ana = sessao.scalars(select(Usuario).where(Usuario.nome_usuario == USUARIA)).one()
        return registrar_movimentacao(sessao, ana, produto_id, tipo, quantidade, **outros).id


def desativar(servidor: Servidor, produto_id: int) -> None:
    with servidor.sessao() as sessao:
        sessao.get(Produto, produto_id).ativo = False
        sessao.commit()
