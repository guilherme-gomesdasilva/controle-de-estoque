"""Tabela de movimentações de estoque: entrada, saída, perda e ajuste.

É o "livro-caixa" do estoque. Regras importantes:
- Movimentações NUNCA são alteradas nem apagadas. Um erro se corrige com uma
  nova movimentação do tipo ajuste. Assim o histórico fica completo e confiável.
- A quantidade tem sinal: positiva quando entra, negativa quando sai. O estoque
  de um produto é a soma das quantidades das movimentações dele.
"""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import DDL, CheckConstraint, Enum, ForeignKey, Index, String, event
from sqlalchemy.orm import Mapped, mapped_column, relationship, validates

from app.models.base import Base
from app.models.produto import Produto
from app.models.tipos import DataHoraUTC, agora_utc, exigir_inteiro
from app.models.usuario import Usuario


class TipoMovimentacao(StrEnum):
    ENTRADA = "entrada"  # compra, devolução de fornecedor... (quantidade positiva)
    SAIDA = "saida"  # venda, uso na assistência... (quantidade negativa)
    PERDA = "perda"  # defeito, quebra, furto... (quantidade negativa, exige motivo)
    AJUSTE = "ajuste"  # correção de erro ou contagem (positiva ou negativa, exige observação)


class MotivoPerda(StrEnum):
    DEFEITO = "defeito"
    QUEBRA = "quebra"
    FURTO = "furto"
    VENCIMENTO = "vencimento"
    OUTRO = "outro"  # exige observação explicando


def _enum_como_texto(enum, nome_da_regra: str) -> Enum:
    """Guarda o enum como texto comum + uma regra CHECK com os valores permitidos.

    (Em vez do tipo ENUM próprio do PostgreSQL, que o SQLite não tem e que é
    mais trabalhoso de alterar numa migração.)
    """
    return Enum(
        enum,
        native_enum=False,
        create_constraint=True,
        name=nome_da_regra,
        length=20,
        values_callable=lambda itens: [item.value for item in itens],  # grava "entrada", não "ENTRADA"
        validate_strings=True,
    )


class Movimentacao(Base):
    __tablename__ = "movimentacoes"
    # Regras conferidas pelo próprio banco. Mesmo que algum código tenha um erro,
    # uma movimentação inconsistente não consegue ser gravada.
    __table_args__ = (
        # O sinal da quantidade combina com o tipo.
        CheckConstraint(
            "(tipo = 'entrada' AND quantidade > 0)"
            " OR (tipo IN ('saida', 'perda') AND quantidade < 0)"
            " OR (tipo = 'ajuste' AND quantidade <> 0)",
            name="sinal_da_quantidade",
        ),
        # Perda sempre tem motivo; os outros tipos nunca têm.
        CheckConstraint(
            "(tipo = 'perda' AND motivo_perda IS NOT NULL)"
            " OR (tipo <> 'perda' AND motivo_perda IS NULL)",
            name="motivo_so_em_perda",
        ),
        # Ajuste e perda com motivo "outro" precisam de uma observação explicando.
        CheckConstraint(
            "observacao IS NOT NULL"
            " OR (tipo <> 'ajuste' AND (motivo_perda IS NULL OR motivo_perda <> 'outro'))",
            name="observacao_obrigatoria",
        ),
        CheckConstraint(
            "observacao IS NULL OR length(trim(observacao)) > 0", name="observacao_nao_vazia"
        ),
        # Só um ajuste pode dizer qual movimentação está corrigindo.
        CheckConstraint(
            "movimentacao_corrigida_id IS NULL OR tipo = 'ajuste'", name="correcao_so_em_ajuste"
        ),
        CheckConstraint("custo_unitario_centavos >= 0", name="custo_nao_negativo"),
        CheckConstraint("preco_unitario_centavos >= 0", name="preco_nao_negativo"),
        CheckConstraint("estoque_apos >= 0", name="estoque_apos_nao_negativo"),
        # Índices: deixam rápidas as buscas do histórico (por período, por
        # produto no período e por tipo).
        Index("ix_movimentacoes_criado_em", "criado_em"),
        Index("ix_movimentacoes_produto_id_criado_em", "produto_id", "criado_em"),
        Index("ix_movimentacoes_tipo", "tipo"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)

    # ondelete="RESTRICT": o banco não deixa apagar um produto ou usuário que
    # tenha movimentações (eles são desativados, nunca apagados).
    produto_id: Mapped[int] = mapped_column(ForeignKey("produtos.id", ondelete="RESTRICT"))
    tipo: Mapped[TipoMovimentacao] = mapped_column(_enum_como_texto(TipoMovimentacao, "tipo_valido"))
    # Com sinal: +10 (entraram 10), -3 (saíram 3).
    # Números inteiros: garantido pelo @validates abaixo (tudo que passa pelo
    # SQLAlchemy) e, no PostgreSQL, também pelo próprio tipo da coluna.
    quantidade: Mapped[int]
    motivo_perda: Mapped[MotivoPerda | None] = mapped_column(
        _enum_como_texto(MotivoPerda, "motivo_perda_valido")
    )
    observacao: Mapped[str | None] = mapped_column(String(500))
    # Num ajuste: qual movimentação errada ele corrige (opcional).
    movimentacao_corrigida_id: Mapped[int | None] = mapped_column(
        ForeignKey("movimentacoes.id", ondelete="RESTRICT")
    )

    # Cópia do custo e do preço do produto NO MOMENTO da movimentação. Se o
    # preço mudar depois, o relatório do mês continua mostrando o valor da época.
    custo_unitario_centavos: Mapped[int]
    preco_unitario_centavos: Mapped[int]
    # Estoque do produto logo depois desta movimentação (ajuda a conferir o histórico).
    estoque_apos: Mapped[int]

    # Quem fez e quando.
    usuario_id: Mapped[int] = mapped_column(ForeignKey("usuarios.id", ondelete="RESTRICT"))
    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC(), default=agora_utc)

    # Atalhos para acessar o produto e o usuário (ex.: movimentacao.produto.nome).
    produto: Mapped[Produto] = relationship()
    usuario: Mapped[Usuario] = relationship()

    @validates("quantidade", "custo_unitario_centavos", "preco_unitario_centavos", "estoque_apos")
    def _validar_numero_inteiro(self, campo: str, valor: object) -> int:
        return exigir_inteiro(campo, valor)

    def __repr__(self) -> str:
        return (
            f"<Movimentacao id={self.id} tipo={self.tipo} produto_id={self.produto_id} "
            f"quantidade={self.quantidade}>"
        )


class MovimentacaoImutavel(Exception):
    """Tentativa de alterar ou apagar uma movimentação já gravada."""


# A regra "movimentação gravada nunca muda" é garantida em DUAS camadas:
#
# 1. Eventos do SQLAlchemy (abaixo): barram alterar/apagar um objeto
#    Movimentacao e dão uma mensagem clara. Mas só valem para objetos: um
#    update(...) em massa ou um SQL escrito à mão passariam por fora.
# 2. Triggers no banco: o próprio banco recusa qualquer UPDATE ou DELETE na
#    tabela, venha de onde vier. As migrações criam os triggers no banco real;
#    os DDL no fim deste arquivo criam os mesmos triggers quando as tabelas são
#    criadas direto pelos models (como nos testes).
@event.listens_for(Movimentacao, "before_update")
def _impedir_alteracao(_mapper, _conexao, movimentacao: Movimentacao) -> None:
    raise MovimentacaoImutavel(
        f"A movimentação {movimentacao.id} não pode ser alterada. Para corrigir, registre um ajuste."
    )


@event.listens_for(Movimentacao, "before_delete")
def _impedir_exclusao(_mapper, _conexao, movimentacao: Movimentacao) -> None:
    raise MovimentacaoImutavel(
        f"A movimentação {movimentacao.id} não pode ser apagada. Para corrigir, registre um ajuste."
    )


# --- Triggers do banco (camada 2) ----------------------------------------
# Um trigger é um comando que o banco roda sozinho antes de cada alteração.
# Aqui ele cancela a alteração com uma mensagem. O SQL é diferente em cada banco.
# (As migrações "cria tabela movimentacoes" e "trigger do postgresql usa erro
# de integridade" têm cópias deste SQL.) No PostgreSQL, o ERRCODE faz o erro
# chegar como IntegrityError, igual ao SQLite.

MENSAGEM_ALTERACAO = "Movimentações não podem ser alteradas. Para corrigir, registre um ajuste."
MENSAGEM_EXCLUSAO = "Movimentações não podem ser apagadas. Para corrigir, registre um ajuste."

TRIGGERS_SQLITE = [
    f"""CREATE TRIGGER movimentacoes_impedir_alteracao BEFORE UPDATE ON movimentacoes
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_ALTERACAO}'); END""",
    f"""CREATE TRIGGER movimentacoes_impedir_exclusao BEFORE DELETE ON movimentacoes
BEGIN SELECT RAISE(ABORT, '{MENSAGEM_EXCLUSAO}'); END""",
]

TRIGGERS_POSTGRESQL = [
    f"""CREATE FUNCTION movimentacoes_impedir_mudanca() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    IF TG_OP = 'UPDATE' THEN
        RAISE EXCEPTION '{MENSAGEM_ALTERACAO}' USING ERRCODE = 'integrity_constraint_violation';
    END IF;
    RAISE EXCEPTION '{MENSAGEM_EXCLUSAO}' USING ERRCODE = 'integrity_constraint_violation';
END;
$$""",
    """CREATE TRIGGER movimentacoes_impedir_mudanca BEFORE UPDATE OR DELETE ON movimentacoes
FOR EACH ROW EXECUTE FUNCTION movimentacoes_impedir_mudanca()""",
]

for _sql in TRIGGERS_SQLITE:
    event.listen(Movimentacao.__table__, "after_create", DDL(_sql).execute_if(dialect="sqlite"))
for _sql in TRIGGERS_POSTGRESQL:
    event.listen(Movimentacao.__table__, "after_create", DDL(_sql).execute_if(dialect="postgresql"))
# No PostgreSQL, a função não some junto com a tabela: apagamos à parte.
event.listen(
    Movimentacao.__table__,
    "after_drop",
    DDL("DROP FUNCTION IF EXISTS movimentacoes_impedir_mudanca()").execute_if(dialect="postgresql"),
)
