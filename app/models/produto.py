"""Tabela de produtos."""

from datetime import datetime

from sqlalchemy import CheckConstraint, String, true
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.models.base import Base
from app.models.tipos import DataHoraUTC, agora_utc


class Produto(Base):
    __tablename__ = "produtos"
    # Regras conferidas pelo próprio banco (CHECK). São a última barreira:
    # mesmo que algum código tenha um erro, o banco recusa o valor inválido.
    __table_args__ = (
        CheckConstraint("custo_centavos >= 0", name="custo_nao_negativo"),
        CheckConstraint("preco_venda_centavos >= 0", name="preco_nao_negativo"),
        CheckConstraint("estoque_minimo >= 0", name="estoque_minimo_nao_negativo"),
        CheckConstraint("estoque_atual >= 0", name="estoque_atual_nao_negativo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    # Texto livre (ex.: "Cabos", "Películas"). A tela vai sugerir as já usadas.
    categoria: Mapped[str] = mapped_column(String(60))

    # Código que a loja usa para identificar o produto. Único.
    codigo_interno: Mapped[str] = mapped_column(String(30), unique=True)
    # Código de barras (EAN). Opcional. Quando preenchido, é único.
    # (Vários produtos sem EAN podem existir: o banco não compara valores vazios.)
    ean: Mapped[str | None] = mapped_column(String(14), unique=True)

    # Dinheiro sempre em centavos, como número inteiro: R$ 12,50 = 1250.
    custo_centavos: Mapped[int]
    preco_venda_centavos: Mapped[int]

    # Abaixo deste número, o produto aparece no alerta de estoque baixo.
    estoque_minimo: Mapped[int] = mapped_column(default=0, server_default="0")
    # Quantidade em estoque agora. Só muda por meio de movimentações
    # (entrada, saída, perda, ajuste), nunca editando o produto.
    estoque_atual: Mapped[int] = mapped_column(default=0, server_default="0")

    # Produto não é apagado (ele tem histórico); é desativado.
    ativo: Mapped[bool] = mapped_column(default=True, server_default=true())

    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC(), default=agora_utc)
    # onupdate: o SQLAlchemy atualiza a data sozinho a cada alteração.
    atualizado_em: Mapped[datetime] = mapped_column(DataHoraUTC(), default=agora_utc, onupdate=agora_utc)

    @validates("custo_centavos", "preco_venda_centavos", "estoque_minimo", "estoque_atual")
    def _validar_numero_inteiro(self, campo: str, valor: object) -> int:
        """Só aceita números inteiros nos campos de dinheiro e de estoque.

        Por quê? O SQLite aceitaria gravar 1.5 numa coluna de inteiros
        ("um centavo e meio", "meia unidade"). O PostgreSQL recusaria,
        mas é melhor barrar aqui, igual para os dois bancos.
        """
        # bool é um tipo de int no Python (True vale 1), por isso a recusa explícita.
        if not isinstance(valor, int) or isinstance(valor, bool):
            raise TypeError(
                f"{campo} deve ser um número inteiro (dinheiro em centavos, estoque em unidades)."
            )
        return valor

    @property
    def abaixo_do_minimo(self) -> bool:
        """True quando o estoque está abaixo do mínimo (aparece no alerta).

        "Abaixo" mesmo: com mínimo 5, o alerta aparece com 4 unidades, não com 5.
        Assim, um produto com mínimo 0 e estoque 0 não gera alerta.
        """
        return self.estoque_atual < self.estoque_minimo

    def __repr__(self) -> str:
        return f"<Produto id={self.id} codigo_interno={self.codigo_interno!r} nome={self.nome!r}>"
