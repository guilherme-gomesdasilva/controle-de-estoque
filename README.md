# Controle de Estoque

[![Testes](https://github.com/guilherme-gomesdasilva/controle-de-estoque/actions/workflows/testes.yml/badge.svg)](https://github.com/guilherme-gomesdasilva/controle-de-estoque/actions/workflows/testes.yml)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue.svg)](LICENSE)

Sistema web de controle de estoque para pequenas lojas de **informática,
celulares e assistência técnica**. Projeto de portfólio, feito para ser
simples de ler e de rodar.

> **Status:** versão 1 concluída: todas as telas e regras prontas e testadas.

**Experimente:** https://controle-de-estoque-demo.onrender.com: clique em
**Entrar como visitante** (sem cadastro). É uma [demonstração](#demonstração)
com dados de exemplo; fique à vontade para testar, tudo volta ao início sozinho.

O servidor gratuito "dorme" sem uso, então o primeiro acesso pode levar cerca
de 1 minuto. O sistema de verdade fica em
https://controle-de-estoque-9fy0.onrender.com e pede login (não há cadastro
público).

![Tela de estoque, com os produtos a repor no topo](docs/capturas/estoque.png)

## O que o sistema faz

- **Login** com usuário e senha (a senha é guardada só como hash Argon2).
- **Produtos:** cadastro com nome, categoria, código interno, código de
  barras (EAN, opcional), custo, preço de venda e estoque mínimo. Produtos não
  são apagados, só desativados.
- **Movimentações:** entrada, saída, perda (com motivo: defeito, quebra,
  furto, vencimento ou outro) e ajuste. Cada uma guarda quem fez e quando.
- **Estoque atual** de cada produto, com a lista do que precisa ser reposto.
- **Histórico** de movimentações, com filtros por período, produto e tipo.
- **Relatório do mês** em Excel: resumo por produto, todas as movimentações
  e as perdas por motivo.

### Telas

As capturas usam dados de exemplo (uma loja fictícia, com movimentações ao
longo de dezembro).

**Login.** Usuário e senha; a mensagem de erro não diz qual dos dois está errado.

<img src="docs/capturas/login.png" alt="Tela de login com a mensagem Usuário ou senha incorretos" width="360">

**Início.** Atalhos para cada tela, logo depois do login.

![Página inicial com atalhos em cartões para cada tela](docs/capturas/inicio.png)

**Produtos.** Lista com busca e filtro por categoria; o que está abaixo do
mínimo ganha uma etiqueta. Cadastro e edição numa janela, com os valores em reais.

![Lista de produtos com preço, estoque e situação](docs/capturas/produtos.png)
![Janela de edição de um produto](docs/capturas/produto-edicao.png)

**Movimentações.** Busca por nome, código interno ou código de barras (funciona
com leitor de código de barras). Os campos mudam conforme o tipo: a perda pede
o motivo, e o ajuste pede uma explicação.

![Registro de uma perda por quebra](docs/capturas/movimentacoes.png)

**Estoque.** O que precisa ser reposto (zerados primeiro, com quanto comprar)
e a situação de todos os produtos ativos. A imagem do topo desta página é esta tela.

**Histórico.** Todas as movimentações, com filtros por período, produto e tipo,
e páginas. Os filtros ficam no endereço, então dá para salvar ou compartilhar
uma busca.

![Histórico de movimentações](docs/capturas/historico.png)

**Relatório do mês.** Escolha do mês e download da planilha do Excel, com três
abas: resumo por produto, todas as movimentações e perdas por motivo.

![Tela do relatório mensal com o aviso de download iniciado](docs/capturas/relatorio.png)

**No celular.** Todas as telas se adaptam: as tabelas viram cartões e o menu
lateral vira um botão "Menu" no topo.

<img src="docs/capturas/estoque-celular.png" alt="Tela de estoque no celular, com cada produto num cartão" width="300">
<img src="docs/capturas/menu-celular.png" alt="Menu aberto no celular, com a lista de telas e a atual destacada" width="300">

## Tecnologias

- **Backend:** Python 3.15, FastAPI, Pydantic, SQLAlchemy 2, Alembic
- **Banco:** SQLite no computador e PostgreSQL (Supabase) em produção; a troca
  é feita só pela variável `DATABASE_URL`
- **Frontend:** HTML, CSS e JavaScript puros (sem framework e sem build),
  servidos pelo próprio FastAPI
- **Relatório:** openpyxl
- **Testes:** pytest (no SQLite e no PostgreSQL) e Playwright (no navegador),
  rodando a cada push no GitHub Actions

## Como rodar (Windows / PowerShell)

Precisa ter instalado: **Python 3.15** e **Git**. Docker só é necessário para
rodar os testes no PostgreSQL (opcional).

```powershell
# 0. Baixar o projeto
git clone https://github.com/guilherme-gomesdasilva/controle-de-estoque.git
cd controle-de-estoque

# 1. Criar e ativar o ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Instalar as dependências (do sistema e dos testes)
pip install -r requirements-dev.txt

# 3. Criar o arquivo de configuração a partir do modelo
Copy-Item .env.example .env
#    Gere uma chave secreta e cole no .env, na linha SECRET_KEY=
python -c "import secrets; print(secrets.token_urlsafe(32))"

# 4. Criar/atualizar as tabelas do banco (aplica as migrações do Alembic)
alembic upgrade head

# 5. Criar o primeiro usuário (pergunta login, nome e senha)
python -m app.scripts.criar_usuario

# 6. Subir o servidor
uvicorn app.main:app --reload
```

Depois abra http://127.0.0.1:8000 e entre com o usuário criado no passo 5.
A documentação automática da API fica em http://127.0.0.1:8000/docs.

> O `.env` vem com `COOKIE_SEGURO=true` (o cookie de login só trafega por
> HTTPS). Chrome, Edge e Firefox aceitam isso em `http://127.0.0.1`; se o
> login não "pegar" no seu navegador, use `COOKIE_SEGURO=false` **só** no
> computador de desenvolvimento.

> Se o PowerShell bloquear o `Activate.ps1`, você tem duas opções:
> - liberar só para a janela atual do terminal:
>   `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
> - ou não ativar e chamar o Python da `.venv` diretamente:
>   `.\.venv\Scripts\python.exe -m pytest -v`

## Testes

```powershell
# No SQLite (padrão, não precisa instalar nada)
pytest -v
```

Sem configuração extra, os testes do PostgreSQL e do navegador aparecem como
*skipped* (pulados). Eles são ligados pelas variáveis abaixo.

A mesma suíte também roda num **PostgreSQL**, que é o banco de produção.
Assim dá para conferir o que o SQLite não mostra, como duas vendas do último
item ao mesmo tempo. Com o Docker:

```powershell
# Um PostgreSQL descartável, só para testes
docker run -d --name estoque-pg-teste -e POSTGRES_USER=estoque `
  -e POSTGRES_PASSWORD=senha-so-de-teste -e POSTGRES_DB=estoque_teste `
  -p 127.0.0.1:5433:5432 postgres:17

$env:TESTE_DATABASE_URL = "postgresql+psycopg://estoque:senha-so-de-teste@127.0.0.1:5433/estoque_teste"
pytest -v
```

> Os testes **apagam tudo o que está no esquema `public`** do banco indicado em
> `TESTE_DATABASE_URL` e recriam as tabelas. Use um banco só para testes.
> Por segurança, eles só aceitam bancos cujo nome termina em `_teste`.
> Para remover o container depois: `docker rm -f estoque-pg-teste`.

### Testes no navegador

A pasta `tests/navegador/` abre as telas num navegador de verdade (com o
Playwright) e usa o sistema como uma pessoa usaria: faz login, cadastra,
registra movimentações, filtra o histórico e baixa o relatório. Cada teste
sobe o próprio servidor, com um banco novo. Eles só rodam quando a variável
`NAVEGADOR` está definida:

```powershell
# Com o Microsoft Edge já instalado no Windows
$env:NAVEGADOR = "msedge"
pytest tests/navegador -v

# Ou com o Chromium do Playwright (baixa o navegador uma vez)
python -m playwright install chromium
$env:NAVEGADOR = "chromium"
pytest tests/navegador -v
```

O GitHub Actions (`.github/workflows/testes.yml`) roda as três frentes a cada
push: SQLite, PostgreSQL e navegador.

## Produção (Render + Supabase)

O sistema roda no [Render](https://render.com) (servidor, a partir do
`Dockerfile`) com o banco PostgreSQL no [Supabase](https://supabase.com),
ambos no plano gratuito e na região leste dos EUA.

1. **Supabase:** crie um projeto (região *East US*). Em **Connect**, copie a
   *Session pooler* e monte o `DATABASE_URL` como explicado no `.env.example`.
2. **Render:** *New > Blueprint* e escolha este repositório. O `render.yaml`
   já descreve o serviço; o Render pede só o `DATABASE_URL` e gera sozinho o
   `SECRET_KEY`.
3. **Primeiro usuário:** no seu computador, aponte para o banco de produção só
   nesta janela do terminal e rode o script. O endereço é pedido sem aparecer
   na tela (ele contém a senha do banco e, digitado direto no comando, ficaria
   gravado no histórico do PowerShell). Precisa do PowerShell 7 (`pwsh`):

   ```powershell
   $env:DATABASE_URL = Read-Host "Cole o DATABASE_URL do Supabase" -MaskInput
   try { python -m app.scripts.criar_usuario }
   finally { Remove-Item Env:DATABASE_URL }   # volta para o banco local
   ```

Como funciona:

- a cada push na `main`, o Render só publica depois que os testes do GitHub
  Actions passam (`autoDeployTrigger: checksPass`);
- ao iniciar, o servidor aplica as migrações pendentes (`alembic upgrade head`);
- o Render confere a saúde do sistema em `/saude`.

No plano gratuito, o Render "dorme" depois de 15 minutos sem acessos (o
primeiro acesso seguinte demora cerca de 1 minuto), e o Supabase pausa o
projeto depois de 7 dias sem uso (reative pelo painel).

### Demonstração

O mesmo `render.yaml` cria um segundo serviço, `controle-de-estoque-demo`,
aberto a qualquer pessoa pelo botão **Entrar como visitante** (sem senha).
Ele é separado do sistema de verdade:

- usa `MODO_DEMO=true` e um banco SQLite num arquivo temporário (`/tmp`), nunca
  o Supabase (com `MODO_DEMO` ligado, o sistema se recusa a usar outro banco);
- ao iniciar com o banco vazio, coloca dados de exemplo: 10 produtos e as
  movimentações dos últimos dias, registradas pelas mesmas regras do sistema;
- quando o servidor dorme e acorda, o arquivo temporário some e tudo
  recomeça, sem apagar nada à força (movimentações nunca são apagadas);
- tem a própria `SECRET_KEY`, e o login diz para qual site vale: um login da
  demonstração nunca vale no sistema de verdade.

Para ver a demonstração no seu computador (num banco à parte, `demo.db`), abra
uma **janela nova** do PowerShell na pasta do projeto, com o ambiente virtual
ativado. As variáveis valem só nessa janela: ao fechá-la, tudo volta ao normal.

```powershell
$env:MODO_DEMO = "true"; $env:DATABASE_URL = "sqlite:///./demo.db"
alembic upgrade head
uvicorn app.main:app
```

Atenção ao plano gratuito: as **750 horas por mês** do Render são somadas entre
todos os serviços. Os dois dormem sem uso, então isso costuma sobrar. Mas, se
algo mantiver a demonstração acordada o tempo todo (robôs acessando o link,
por exemplo), as horas podem acabar, e o Render suspende **os dois** serviços
até o mês seguinte. O consumo aparece no painel do Render (*Billing*).

## Estrutura

```
app/
  routers/    rotas da API (finas: recebem, chamam o serviço, respondem)
  services/   regras de negócio (movimentações, estoque, relatório)
  models/     tabelas do banco (SQLAlchemy)
  schemas/    formato de entrada e saída da API (Pydantic)
  scripts/    criar_usuario
  demo.py     dados de exemplo do site de demonstração
alembic/      migrações do banco
frontend/     páginas HTML, CSS e um arquivo JavaScript por tela
tests/        testes (pytest)
  navegador/  testes das telas num navegador de verdade (Playwright)
.github/      integração contínua (GitHub Actions)
docs/         capturas de tela usadas neste README
Dockerfile    como montar o sistema para produção
render.yaml   descrição dos serviços no Render (sistema e demonstração)
```

## Decisões do projeto

- **Dinheiro em centavos (número inteiro).** `float` causa erros de
  arredondamento (`0.1 + 0.2` dá `0.30000000000000004`). A tela converte
  "12,50" para 1250 e de volta.
- **Estoque nunca negativo, mesmo com vendas ao mesmo tempo.** O estoque muda
  numa única instrução no banco, que soma e confere ao mesmo tempo
  (`UPDATE ... WHERE estoque_atual + variacao >= 0`). Assim, duas vendas do
  último item não passam juntas. Um teste no PostgreSQL faz 20 vendas
  simultâneas para conferir isso. Uma regra `CHECK` no banco é a última
  barreira.
- **Movimentações nunca são apagadas nem editadas.** Um erro é corrigido com
  uma movimentação de ajuste, que pode apontar o lançamento que corrige. A
  regra é garantida em duas camadas: o código recusa, e um trigger no
  próprio banco recusa também.
- **Preço e custo copiados para cada movimentação.** Se o preço do produto
  mudar depois, o relatório continua mostrando o valor da época.
- **Datas em UTC no banco; filtros e relatório no horário de Brasília.**
  "Março" significa março no horário de Brasília, inclusive nos anos em que
  ainda existia horário de verão.
- **Mudanças no banco só por migração do Alembic**, testadas no SQLite e no
  PostgreSQL.
- **Segurança:**
  - login num cookie `HttpOnly` e `SameSite=Strict`, que o JavaScript não lê;
  - pedidos que mudam dados (POST, PUT, PATCH, DELETE) vindos de outro site são
    recusados, com base nos cabeçalhos `Sec-Fetch-Site` e `Origin` que o
    próprio navegador envia (pedidos sem nenhum dos dois, como os de scripts
    e do `curl`, passam: esse ataque só existe dentro de um navegador, e os
    navegadores atuais sempre mandam pelo menos um deles);
  - cabeçalhos de segurança (CSP, `nosniff` e, em HTTPS, HSTS: depois do
    primeiro acesso por HTTPS, o navegador usa só HTTPS neste endereço por um
    ano);
  - todo texto vindo do banco entra na página como texto, nunca como HTML;
  - a planilha do Excel não executa fórmulas vindas dos dados.
- **Textos e mensagens de erro em português**, inclusive os erros de validação da API.

## Fora da versão 1

Várias lojas no mesmo sistema e uso sem internet não fazem parte da v1, mas o
projeto não fecha a porta para eles. As regras ficam em `services/`, e as
movimentações, que só recebem inserções e guardam autor e horário, são um
bom ponto de partida para sincronizar dados no futuro.

## Licença

Distribuído sob a [licença MIT](LICENSE): pode usar, copiar, modificar e
distribuir, desde que mantenha o aviso de copyright e o texto da licença.
