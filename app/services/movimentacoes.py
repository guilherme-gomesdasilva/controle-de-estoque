"""Regras de negócio das movimentações de estoque.

Toda mudança no estoque passa por registrar_movimentacao(). Ela:
1. confere as regras (tipo, quantidade, motivo, observação, correção);
2. atualiza o estoque do produto SEM deixar ficar negativo;
3. grava a movimentação com cópia de custo/preço, quem fez e o saldo final.
Os passos 2 e 3 são salvos juntos (mesmo commit): ou acontecem os dois, ou nenhum.

Transação: registrar_movimentacao() faz o commit no fim, ou o rollback se der
qualquer erro. Por isso, chame-a com uma sessão SEM alterações pendentes: elas
seriam confirmadas (ou descartadas) junto com a movimentação.
"""

from datetime import date, datetime

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session, selectinload

from app.datas import fim_do_dia_em_utc, inicio_do_dia_em_utc

from app.models import MotivoPerda, Movimentacao, Produto, TipoMovimentacao, Usuario
from app.services.produtos import ProdutoNaoEncontrado

# Limite de segurança por movimentação. Pega erros de digitação absurdos e
# evita estourar a coluna de inteiros do banco (máximo de ~2,1 bilhões).
QUANTIDADE_MAXIMA = 1_000_000
TAMANHO_MAXIMO_OBSERVACAO = 500

# Tipos que tiram produtos do estoque (a quantidade é gravada negativa).
TIPOS_QUE_TIRAM = (TipoMovimentacao.SAIDA, TipoMovimentacao.PERDA)


class MovimentacaoInvalida(ValueError):
    """Dados da movimentação não seguem as regras. Mensagem em português."""


class EstoqueInsuficiente(MovimentacaoInvalida):
    """A movimentação deixaria o estoque negativo."""


class ProdutoDesativado(MovimentacaoInvalida):
    """Produto desativado não recebe movimentações."""


class FiltroInvalido(ValueError):
    """Filtro do histórico sem sentido (ex.: data final antes da inicial)."""


def registrar_movimentacao(
    sessao: Session,
    usuario: Usuario,
    produto_id: int,
    tipo: TipoMovimentacao,
    quantidade: int,
    motivo_perda: MotivoPerda | None = None,
    observacao: str | None = None,
    movimentacao_corrigida_id: int | None = None,
    *,
    criado_em: datetime | None = None,
) -> Movimentacao:
    """Registra uma movimentação e atualiza o estoque do produto.

    quantidade:
    - entrada, saída e perda: informe a quantidade POSITIVA (ex.: 3);
      o sinal é aplicado aqui (saída de 3 vira -3).
    - ajuste: informe com sinal: +3 para aumentar, -3 para diminuir.

    criado_em: só para os dados de exemplo da demonstração (app/demo.py), que
    precisam de datas nos dias anteriores. A API nunca passa este valor (o
    pedido não tem esse campo): lá, o momento é sempre o do servidor.
    """
    tipo = _converter(TipoMovimentacao, tipo, "Tipo inválido: use entrada, saida, perda ou ajuste.")
    if motivo_perda is not None:
        motivo_perda = _converter(
            MotivoPerda, motivo_perda, "Motivo inválido: use defeito, quebra, furto, vencimento ou outro."
        )
    observacao = _limpar_observacao(observacao)
    variacao = _calcular_variacao(tipo, quantidade)
    _conferir_motivo_e_observacao(tipo, motivo_perda, observacao)

    try:
        produto = sessao.get(Produto, produto_id)
        if produto is None:
            raise ProdutoNaoEncontrado("Produto não encontrado.")
        if movimentacao_corrigida_id is not None:
            _conferir_correcao(sessao, tipo, produto, movimentacao_corrigida_id)

        novo_estoque, custo, preco = _aplicar_variacao_no_estoque(sessao, produto_id, variacao)

        movimentacao = Movimentacao(
            produto_id=produto_id,
            tipo=tipo,
            quantidade=variacao,
            motivo_perda=motivo_perda,
            observacao=observacao,
            movimentacao_corrigida_id=movimentacao_corrigida_id,
            # Cópia dos valores de agora (lidos do banco no mesmo passo do
            # estoque): se o preço mudar depois, o relatório continua
            # mostrando o valor da época.
            custo_unitario_centavos=custo,
            preco_unitario_centavos=preco,
            estoque_apos=novo_estoque,
            usuario_id=usuario.id,
        )
        if criado_em is not None:
            movimentacao.criado_em = criado_em
        sessao.add(movimentacao)
        sessao.commit()  # grava a movimentação e o novo estoque juntos
    except Exception:
        # Qualquer erro (regra recusada, falha ao gravar...): desfaz tudo, inclusive
        # a mudança no estoque, e deixa a sessão pronta para ser usada de novo.
        sessao.rollback()
        raise
    return movimentacao


def _converter(enum, valor, mensagem_de_erro: str):
    """Transforma o texto recebido ("entrada") no valor do enum, ou recusa."""
    try:
        return enum(valor)
    except ValueError:
        raise MovimentacaoInvalida(mensagem_de_erro) from None


def _limpar_observacao(observacao: str | None) -> str | None:
    """Tira espaços, tabulações e quebras de linha das pontas. Vazio vira None."""
    if observacao is None:
        return None
    observacao = observacao.strip()
    if len(observacao) > TAMANHO_MAXIMO_OBSERVACAO:
        raise MovimentacaoInvalida(
            f"A observação pode ter no máximo {TAMANHO_MAXIMO_OBSERVACAO} caracteres."
        )
    return observacao or None


def _calcular_variacao(tipo: TipoMovimentacao, quantidade: int) -> int:
    """Confere a quantidade e devolve quanto o estoque vai mudar (com sinal)."""
    # bool é um tipo de int no Python (True vale 1), por isso a recusa explícita.
    if not isinstance(quantidade, int) or isinstance(quantidade, bool):
        raise MovimentacaoInvalida("A quantidade deve ser um número inteiro.")
    if abs(quantidade) > QUANTIDADE_MAXIMA:
        raise MovimentacaoInvalida(f"A quantidade pode ser no máximo {QUANTIDADE_MAXIMA}.")

    if tipo == TipoMovimentacao.AJUSTE:
        if quantidade == 0:
            raise MovimentacaoInvalida(
                "No ajuste, informe quanto aumentar (ex.: 3) ou diminuir (ex.: -3). Zero não muda nada."
            )
        return quantidade

    if quantidade <= 0:
        raise MovimentacaoInvalida("A quantidade deve ser maior que zero.")
    return -quantidade if tipo in TIPOS_QUE_TIRAM else quantidade


def _conferir_motivo_e_observacao(
    tipo: TipoMovimentacao, motivo_perda: MotivoPerda | None, observacao: str | None
) -> None:
    if tipo == TipoMovimentacao.PERDA and motivo_perda is None:
        raise MovimentacaoInvalida(
            "Informe o motivo da perda: defeito, quebra, furto, vencimento ou outro."
        )
    if tipo != TipoMovimentacao.PERDA and motivo_perda is not None:
        raise MovimentacaoInvalida("O motivo só é usado em perdas.")
    if motivo_perda == MotivoPerda.OUTRO and observacao is None:
        raise MovimentacaoInvalida("Na perda por outro motivo, explique o que aconteceu na observação.")
    if tipo == TipoMovimentacao.AJUSTE and observacao is None:
        raise MovimentacaoInvalida("No ajuste, explique na observação o motivo da correção.")


def _conferir_correcao(
    sessao: Session, tipo: TipoMovimentacao, produto: Produto, movimentacao_corrigida_id: int
) -> None:
    """Confere a movimentação que um ajuste diz estar corrigindo."""
    if tipo != TipoMovimentacao.AJUSTE:
        raise MovimentacaoInvalida("Só um ajuste pode corrigir outra movimentação.")
    corrigida = sessao.get(Movimentacao, movimentacao_corrigida_id)
    if corrigida is None:
        raise MovimentacaoInvalida("A movimentação a corrigir não foi encontrada.")
    if corrigida.produto_id != produto.id:
        raise MovimentacaoInvalida(
            f"A movimentação {corrigida.id} é de outro produto, não de '{produto.nome}'."
        )


def _aplicar_variacao_no_estoque(sessao: Session, produto_id: int, variacao: int) -> tuple[int, int, int]:
    """Soma a variação ao estoque, sem deixar ficar negativo.

    Devolve (novo estoque, custo, preço), todos lidos do banco no mesmo passo.

    Por que não simplesmente "ler o estoque, conferir e gravar"? Porque duas
    vendas ao mesmo tempo poderiam ler o mesmo estoque (ex.: 5) e vender 5 cada.
    Aqui é UMA instrução só no banco:
        UPDATE produtos SET estoque_atual = estoque_atual + variacao
        WHERE id = ... AND ativo AND estoque_atual + variacao >= 0
        RETURNING estoque_atual, custo_centavos, preco_venda_centavos
    O banco faz a conta e as conferências juntas, com os valores mais recentes
    (inclusive se alguém acabou de desativar o produto ou mudar o preço).
    Se alguma conferência falhar, nenhuma linha é alterada e nada é devolvido.
    Funciona igual no SQLite e no PostgreSQL.
    """
    instrucao = (
        update(Produto)
        .where(
            Produto.id == produto_id,
            Produto.ativo.is_(True),
            Produto.estoque_atual + variacao >= 0,
        )
        .values(estoque_atual=Produto.estoque_atual + variacao)
        .returning(Produto.estoque_atual, Produto.custo_centavos, Produto.preco_venda_centavos)
    )
    resultado = sessao.execute(instrucao).one_or_none()
    if resultado is not None:
        novo_estoque, custo, preco = resultado
        return novo_estoque, custo, preco

    # Nada foi alterado: descobre o motivo, lendo os valores atuais no banco.
    atual = sessao.execute(
        select(Produto.nome, Produto.ativo, Produto.estoque_atual).where(Produto.id == produto_id)
    ).one_or_none()
    if atual is None:
        raise ProdutoNaoEncontrado("Produto não encontrado.")
    if not atual.ativo:
        raise ProdutoDesativado(
            f"O produto '{atual.nome}' está desativado. Reative-o para registrar movimentações."
        )
    raise EstoqueInsuficiente(
        f"Estoque insuficiente: o produto '{atual.nome}' tem {atual.estoque_atual} "
        f"unidade(s) e você tentou retirar {-variacao}."
    )


def estoque_pelas_movimentacoes(sessao: Session, produto_id: int) -> int:
    """Soma das quantidades de todas as movimentações do produto.

    Deve ser sempre igual a produto.estoque_atual. Usada nos testes para conferir
    que o estoque guardado e o histórico nunca se desencontram.
    """
    consulta = select(func.coalesce(func.sum(Movimentacao.quantidade), 0)).where(
        Movimentacao.produto_id == produto_id
    )
    return sessao.scalar(consulta)


def listar_movimentacoes(
    sessao: Session,
    data_inicio: date | None = None,
    data_fim: date | None = None,
    produto_id: int | None = None,
    tipo: TipoMovimentacao | None = None,
    pagina: int = 1,
    por_pagina: int = 50,
) -> tuple[list[Movimentacao], int]:
    """Histórico de movimentações, das mais recentes para as mais antigas.

    As datas são dias no horário da loja (Brasília) e incluem o dia inteiro:
    de 01/03 a 31/03 pega desde 01/03 00:00 até 31/03 23:59:59.
    Devolve (movimentações da página pedida, total que atende aos filtros).
    """
    if data_inicio and data_fim and data_fim < data_inicio:
        raise FiltroInvalido("A data final não pode ser anterior à data inicial.")

    filtros = []
    if data_inicio:
        filtros.append(Movimentacao.criado_em >= inicio_do_dia_em_utc(data_inicio))
    if data_fim:
        filtros.append(Movimentacao.criado_em < fim_do_dia_em_utc(data_fim))
    if produto_id is not None:
        filtros.append(Movimentacao.produto_id == produto_id)
    if tipo is not None:
        filtros.append(Movimentacao.tipo == tipo)

    total = sessao.scalar(select(func.count()).select_from(Movimentacao).where(*filtros))
    consulta = (
        select(Movimentacao)
        .where(*filtros)
        .order_by(Movimentacao.criado_em.desc(), Movimentacao.id.desc())
        .offset((pagina - 1) * por_pagina)
        .limit(por_pagina)
        # Carrega produtos e usuários da página numa consulta só, em vez de
        # uma consulta por movimentação.
        .options(selectinload(Movimentacao.produto), selectinload(Movimentacao.usuario))
    )
    return list(sessao.scalars(consulta)), total
