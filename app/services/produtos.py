"""Regras de negócio dos produtos.

As validações de formato (tamanho, número inteiro, EAN...) ficam nos schemas.
Aqui ficam as regras que precisam consultar o banco, como "código já usado".
"""

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Produto
from app.schemas.produtos import ProdutoAtualizacao, ProdutoCriacao


class ProdutoNaoEncontrado(Exception):
    """Não existe produto com o id pedido."""


class ProdutoRepetido(Exception):
    """Código interno ou EAN já usado por outro produto. Mensagem em português."""


def listar_produtos(
    sessao: Session,
    busca: str | None = None,
    categoria: str | None = None,
    ativo: bool | None = None,
    abaixo_do_minimo: bool | None = None,
) -> list[Produto]:
    """Lista os produtos em ordem de nome. Cada filtro só é aplicado se informado."""
    consulta = select(Produto).order_by(Produto.nome, Produto.id)

    if busca:
        # Procura o texto em qualquer parte do nome, do código interno ou do EAN,
        # sem diferenciar maiúsculas de minúsculas. autoescape=True faz % e _
        # digitados pela pessoa serem tratados como texto normal.
        consulta = consulta.where(
            or_(
                Produto.nome.icontains(busca, autoescape=True),
                Produto.codigo_interno.icontains(busca, autoescape=True),
                Produto.ean.contains(busca, autoescape=True),
            )
        )
    if categoria:
        consulta = consulta.where(func.lower(Produto.categoria) == categoria.strip().lower())
    if ativo is not None:
        consulta = consulta.where(Produto.ativo == ativo)
    if abaixo_do_minimo is not None:
        condicao = Produto.estoque_atual < Produto.estoque_minimo
        consulta = consulta.where(condicao if abaixo_do_minimo else ~condicao)

    return list(sessao.scalars(consulta))


def listar_categorias(sessao: Session) -> list[str]:
    """Categorias já usadas, sem repetir, em ordem alfabética (para sugestões na tela).

    "Cabos" e "CABOS" contam como a mesma categoria (como no filtro). Aparece
    a grafia usada em mais produtos.
    """
    consulta = select(Produto.categoria, func.count()).group_by(Produto.categoria)
    grafia_mais_usada: dict[str, tuple[str, int]] = {}  # chave: categoria em minúsculas
    for categoria, quantidade in sessao.execute(consulta):
        chave = categoria.lower()
        if chave not in grafia_mais_usada or quantidade > grafia_mais_usada[chave][1]:
            grafia_mais_usada[chave] = (categoria, quantidade)
    return [grafia_mais_usada[chave][0] for chave in sorted(grafia_mais_usada)]


def obter_produto(sessao: Session, produto_id: int) -> Produto:
    produto = sessao.get(Produto, produto_id)
    if produto is None:
        raise ProdutoNaoEncontrado("Produto não encontrado.")
    return produto


def criar_produto(sessao: Session, dados: ProdutoCriacao) -> Produto:
    _recusar_repetidos(sessao, dados.codigo_interno, dados.ean)
    produto = Produto(**dados.model_dump())
    sessao.add(produto)
    _salvar(sessao, dados.codigo_interno, dados.ean)
    return produto


def atualizar_produto(sessao: Session, produto_id: int, dados: ProdutoAtualizacao) -> Produto:
    produto = obter_produto(sessao, produto_id)
    _recusar_repetidos(sessao, dados.codigo_interno, dados.ean, ignorar_id=produto_id)
    for campo, valor in dados.model_dump().items():
        setattr(produto, campo, valor)
    _salvar(sessao, dados.codigo_interno, dados.ean, ignorar_id=produto_id)
    return produto


def _recusar_repetidos(
    sessao: Session, codigo_interno: str, ean: str | None, ignorar_id: int | None = None
) -> None:
    """Levanta ProdutoRepetido se o código ou o EAN já for de outro produto.

    ignorar_id: na edição, o próprio produto não conta como "outro".
    """
    def outro_produto_com(condicao) -> Produto | None:
        consulta = select(Produto).where(condicao)
        if ignorar_id is not None:
            consulta = consulta.where(Produto.id != ignorar_id)
        return sessao.scalar(consulta)

    existente = outro_produto_com(Produto.codigo_interno == codigo_interno)
    if existente:
        raise ProdutoRepetido(
            f"O código interno '{codigo_interno}' já é usado pelo produto '{existente.nome}'."
        )
    if ean:
        existente = outro_produto_com(Produto.ean == ean)
        if existente:
            raise ProdutoRepetido(f"O código de barras {ean} já é usado pelo produto '{existente.nome}'.")


def _salvar(sessao: Session, codigo_interno: str, ean: str | None, ignorar_id: int | None = None) -> None:
    """Grava no banco.

    Caso raro: duas pessoas salvam o mesmo código ao mesmo tempo. As duas passam
    pela verificação, mas a regra de "único" do banco barra a segunda. Aí
    desfazemos e verificamos de novo, para dar a mensagem com o nome do produto.
    Se nem assim aparecer (o outro produto mudou nesse meio-tempo), usamos o nome
    da regra que o banco informou no erro.
    """
    try:
        sessao.commit()
    except IntegrityError as erro:
        sessao.rollback()
        _recusar_repetidos(sessao, codigo_interno, ean, ignorar_id)
        detalhe_do_banco = str(erro.orig)
        # O SQLite cita a coluna ("produtos.codigo_interno"); o PostgreSQL cita
        # o nome da regra ("uq_produtos_codigo_interno"). Os dois contêm isto:
        if "produtos_codigo_interno" in detalhe_do_banco.replace(".", "_"):
            raise ProdutoRepetido(f"O código interno '{codigo_interno}' já está em uso.") from erro
        if "produtos_ean" in detalhe_do_banco.replace(".", "_"):
            raise ProdutoRepetido(f"O código de barras {ean} já está em uso.") from erro
        raise  # não era repetição: é outro problema, que não deve ser escondido
