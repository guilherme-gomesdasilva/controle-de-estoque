# Controle de Estoque

Sistema web de controle de estoque para pequenas lojas de **informática,
celulares e assistência técnica**.

> 🚧 **Em construção — versão 1.** No momento só existe a base do projeto
> e a rota de saúde (`/saude`).

## O que a versão 1 vai fazer

- Login com usuário e senha (senha guardada só como hash)
- Cadastro de produtos (nome, categoria, código interno, EAN, custo, preço, estoque mínimo)
- Movimentações de entrada, saída e perda (com motivo), registrando quem fez e quando
- Estoque atual de cada produto, com alerta abaixo do mínimo
- Histórico de movimentações com filtros
- Relatório mensal em Excel

## Tecnologias

- **Backend:** Python 3.15, FastAPI, Pydantic, SQLAlchemy 2, Alembic
- **Banco:** SQLite (desenvolvimento) e PostgreSQL/Supabase (produção)
- **Frontend:** HTML, CSS e JavaScript puros (sem framework, sem build)
- **Testes:** pytest

## Como rodar (Windows / PowerShell)

```powershell
# 1. Criar e ativar o ambiente virtual
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Instalar as dependências
pip install -r requirements.txt

# 3. Criar o arquivo de configuração a partir do modelo
Copy-Item .env.example .env
#    Gere uma chave secreta e cole no .env, na linha SECRET_KEY=
python -c "import secrets; print(secrets.token_urlsafe(32))"

# 4. Criar/atualizar as tabelas do banco (aplica as migrações do Alembic)
alembic upgrade head

# 5. Criar o primeiro usuário (pergunta login, nome e senha)
python -m app.scripts.criar_usuario

# 6. Rodar os testes
pytest -v

# 7. Subir o servidor
uvicorn app.main:app --reload
```

Depois abra:

- http://127.0.0.1:8000/saude → deve mostrar `{"ok":true}`
- http://127.0.0.1:8000/docs → documentação automática da API

> Se o PowerShell bloquear o `Activate.ps1`, você tem duas opções:
> - liberar só para a janela atual do terminal:
>   `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass`
> - ou não ativar e chamar o Python da `.venv` diretamente:
>   `.\.venv\Scripts\python.exe -m pytest -v`

## Decisões do projeto

- **Dinheiro em centavos (número inteiro).** `float` causa erros de
  arredondamento (`0.1 + 0.2` dá `0.30000000000000004`).
- **Estoque nunca negativo.** Uma saída ou perda maior que o estoque é bloqueada
  com uma mensagem clara.
- **Movimentações não são apagadas.** Um erro é corrigido com uma movimentação
  de ajuste, o que mantém o histórico completo.
