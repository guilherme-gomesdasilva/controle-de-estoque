# Receita da "caixa" (imagem Docker) que roda o sistema em produção, no Render.
# Com ela, o servidor usa exatamente o Python e as bibliotecas daqui,
# qualquer que seja a máquina do provedor.

FROM python:3.15-slim

# Sem arquivos .pyc, log aparecendo na hora e pip sem guardar cache
# (a caixa fica menor).
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Primeiro só as dependências: enquanto o requirements.txt não mudar, o Docker
# reaproveita esta etapa e as publicações seguintes ficam mais rápidas.
COPY requirements.txt .
RUN pip install -r requirements.txt

# Só o que o sistema precisa para rodar (sem testes, documentação ou .env).
COPY alembic.ini .
COPY alembic ./alembic
COPY app ./app
COPY frontend ./frontend

# Roda com um usuário comum, sem poderes de administrador na caixa: se algo
# der muito errado, o estrago fica limitado.
RUN useradd --create-home --uid 1000 estoque
USER estoque

# Ao iniciar:
# 1. aplica as migrações pendentes (no plano gratuito do Render não existe um
#    passo separado para isso; com um único servidor, fazer aqui é seguro);
# 2. sobe o servidor na porta que o Render informa em $PORT.
# --proxy-headers: o Render recebe o HTTPS e repassa como HTTP; assim o
# sistema sabe que o acesso original era HTTPS. Só o Render chega até a caixa,
# por isso confiar nos cabeçalhos dele (*) é seguro.
CMD ["sh", "-c", "alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-10000} --proxy-headers --forwarded-allow-ips='*'"]
