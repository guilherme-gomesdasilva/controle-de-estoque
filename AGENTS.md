# AGENTS.md — regras do projeto

Instruções para qualquer agente de IA (Claude, Codex etc.) que trabalhe neste
repositório. Leia tudo antes de mudar qualquer código.

## Sobre o projeto

Controle de estoque para pequenas lojas de informática, celulares e assistência
técnica. É um **projeto de portfólio público**: o código precisa ser limpo,
legível e bem explicado.

O autor é estudante iniciante (2º semestre de Engenharia de Software):
- explique as decisões de forma simples;
- prefira código legível a código "esperto";
- comente o **porquê**, não o óbvio.

## Stack

- Python 3.15 + FastAPI + Pydantic
- SQLAlchemy 2 + Alembic (migrações)
- Banco: SQLite local e PostgreSQL (Supabase) em produção, trocando **só** a
  variável de ambiente `DATABASE_URL`
- Frontend: HTML, CSS e JavaScript puros, sem framework e sem build
- Testes: pytest
- Ambiente: Windows, PowerShell, ambiente virtual em `.venv`

## Escopo da versão 1 (só isso, nada além)

1. Login com usuário e senha (senha só como hash, nunca em texto puro)
2. Cadastro de produtos: nome, categoria, código interno, EAN opcional, custo,
   preço de venda e estoque mínimo
3. Movimentações: entrada, saída e perda (perda exige motivo: defeito, quebra,
   furto, vencimento ou outro). Toda movimentação guarda quem fez e quando
4. Estoque atual de cada produto, com alerta abaixo do mínimo
5. Histórico de movimentações com filtro por período, produto e tipo
6. Relatório do mês em Excel

**Fora da v1 (não implementar, mas não fechar a porta):** várias lojas no mesmo
sistema e funcionamento offline.

## Regras de negócio (obrigatórias)

- **Dinheiro em centavos, como inteiro** (`int`). Nunca usar `float` para
  dinheiro. Colunas e campos terminam em `_centavos`.
- **O estoque não pode ficar negativo.** Bloquear saída ou perda maior que o
  estoque, com mensagem clara em português.
- **Movimentações nunca são apagadas nem editadas.** Um erro se corrige com uma
  nova movimentação do tipo ajuste.
- O estoque atual só muda por meio de movimentações.
- **Textos da interface e mensagens de erro em português.**
- Datas são guardadas em UTC; filtros e relatórios usam `America/Sao_Paulo`.
- Senhas só como hash (Argon2). Nunca registrar senha ou token em log.

## Convenções de código

- Nomes do domínio em português (`produto`, `movimentacao`, `estoque_atual`).
- Estrutura:
  - `app/routers/`: rotas (finas: recebem, chamam o serviço, respondem)
  - `app/services/`: regras de negócio
  - `app/models/`: tabelas SQLAlchemy
  - `app/schemas/`: entrada e saída Pydantic
  - `frontend/`: páginas estáticas
  - `tests/`: testes
- Toda regra de negócio tem pelo menos um teste.
- Mudança no banco **sempre** por migração Alembic, nunca à mão. Revise todo
  arquivo gerado (veja `alembic/README`); em especial, padrão de booleano é
  `sa.true()`/`sa.false()`, nunca `sa.text('1')`, que quebra no PostgreSQL.
- Em produção, a migração roda quando a versão nova inicia, com a versão antiga
  ainda atendendo. Por isso, toda migração precisa funcionar com o código
  anterior: nada de apagar ou renomear coluna/tabela em uso de uma vez. Primeiro
  publique o código que deixa de usar; só numa migração seguinte, remova.
- Dependências com versão fixa (`==`); só adicionar o que for usado. O que o
  sistema usa para rodar vai em `requirements.txt` (é o que vai para produção);
  ferramentas de teste vão em `requirements-dev.txt`.

## Comandos (PowerShell)

```powershell
# Ativar o ambiente virtual
.\.venv\Scripts\Activate.ps1

# Instalar dependências (do sistema e dos testes)
pip install -r requirements-dev.txt

# Rodar os testes
pytest -v

# Subir o servidor (http://127.0.0.1:8000)
uvicorn app.main:app --reload

# Migrações (a partir da tarefa do Alembic)
alembic revision --autogenerate -m "descricao"
alembic upgrade head
```

## Forma de trabalhar

- Trabalhe em **passos pequenos**, uma tarefa por vez, cada uma pequena o
  bastante para ser revisada de uma vez.
- Ao terminar cada passo, **pare e espere a aprovação** do autor antes de seguir.
- Rode `pytest` antes de entregar e mostre o resultado com honestidade.
- **Não faça commit nem push sem o autor pedir.**
- Não implemente nada fora do escopo da tarefa atual.

## Revisão pelo Codex

**O trabalho de cada tarefa é revisado pelo Codex** antes de ser considerado
concluído. Ao terminar uma tarefa:
1. os testes precisam estar passando;
2. o Codex revisa as mudanças;
3. os problemas apontados são corrigidos (ou a escolha de não corrigir é
   justificada para o autor);
4. só então a tarefa vai para a aprovação do autor.
