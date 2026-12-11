"""Preparação dos testes no navegador (Playwright).

Estes testes abrem as telas num navegador de verdade, sem janela, e usam o
sistema como uma pessoa usaria: digitam, clicam e conferem o que aparece.

Eles só rodam quando a variável NAVEGADOR está definida:
    NAVEGADOR=chromium  -> o Chromium do Playwright (instale uma vez com
                           "python -m playwright install chromium")
    NAVEGADOR=msedge    -> o Microsoft Edge já instalado no Windows
Sem ela, são pulados: o "pytest" do dia a dia continua rápido e não precisa
de navegador.

Cada teste ganha um banco SQLite novo e o próprio servidor (uvicorn), numa
porta livre. É mais lento, mas um teste nunca depende do que o outro deixou
no banco (e movimentações nem podem ser apagadas para "limpar" entre testes).
"""

import os
import re
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from playwright.sync_api import Browser, Page, expect, sync_playwright
from sqlalchemy.orm import Session

from app.database import criar_engine
from app.services.usuarios import criar_usuario
from tests.alembic_teste import PASTA_DO_PROJETO, criar_config_alembic
from tests.navegador.apoio import ESPERA_PADRAO, NOME_DA_USUARIA, SENHA, USUARIA, Servidor

NAVEGADOR = os.environ.get("NAVEGADOR")

# O navegador registra no console toda resposta de erro. Estas os próprios
# testes provocam de propósito (senha errada, código repetido, servidor
# simulando falha...). Um 404 de um arquivo que sumiu, por exemplo, NÃO entra.
ERROS_ESPERADOS = re.compile(r"^Failed to load resource: the server responded with a status of (401|409|422|500|502)\b")


@pytest.fixture(scope="session")
def navegador() -> Iterator[Browser]:
    if not NAVEGADOR:
        pytest.skip("defina NAVEGADOR=chromium (ou msedge) para rodar os testes no navegador")
    with sync_playwright() as playwright:
        if NAVEGADOR == "chromium":
            browser = playwright.chromium.launch()
        else:
            # "msedge" ou "chrome": usa o navegador já instalado no computador.
            browser = playwright.chromium.launch(channel=NAVEGADOR)
        yield browser
        browser.close()


def pytest_configure(config):
    config.addinivalue_line(
        "markers", "demonstracao: o servidor do teste roda como site de demonstração (MODO_DEMO=true)"
    )
    config.addinivalue_line(
        "markers", "aceita_erro_http(codigo): o teste provoca de propósito uma resposta com este código"
    )


@pytest.fixture
def servidor(navegador, tmp_path, request) -> Iterator[Servidor]:
    """Banco novo (com as migrações e a usuária "ana") e um servidor só deste teste.

    Com @pytest.mark.demonstracao, o servidor roda como site de demonstração:
    o banco começa vazio (sem a "ana") e o próprio servidor coloca os dados de
    exemplo ao iniciar.
    """
    demonstracao = request.node.get_closest_marker("demonstracao") is not None
    url_do_banco = f"sqlite:///{(tmp_path / 'estoque.db').as_posix()}"
    command.upgrade(criar_config_alembic(url_do_banco), "head")
    engine = criar_engine(url_do_banco)
    if not demonstracao:
        with Session(engine) as sessao:
            criar_usuario(sessao, USUARIA, NOME_DA_USUARIA, SENHA)

    porta = _porta_livre()
    ambiente = {
        **os.environ,
        "DATABASE_URL": url_do_banco,
        "SECRET_KEY": "chave-dos-testes-no-navegador-com-mais-de-32-caracteres",
        # Chromium e Edge aceitam o cookie "Secure" em http://localhost.
        "COOKIE_SEGURO": "true",
        "MODO_DEMO": "true" if demonstracao else "false",
    }
    url = f"http://localhost:{porta}"
    # "with" e "finally" garantem que o log, o servidor e o banco são fechados
    # mesmo se algo der errado no meio (até ao iniciar o processo).
    try:
        with (tmp_path / "servidor.log").open("w", encoding="utf-8") as log:
            processo = subprocess.Popen(
                [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(porta)],
                cwd=PASTA_DO_PROJETO,
                env=ambiente,
                stdout=log,
                stderr=subprocess.STDOUT,
            )
            try:
                _esperar_o_servidor_subir(url, processo, tmp_path / "servidor.log")
                yield Servidor(url=url, engine=engine)
            finally:
                processo.terminate()
                try:
                    processo.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    processo.kill()  # não encerrou por bem: força
                    processo.wait()
    finally:
        engine.dispose()


@pytest.fixture
def pagina(navegador, servidor, request) -> Iterator[Page]:
    """Aba nova (sem cookies de outros testes), em tamanho de computador.

    No fim, o teste falha se apareceu algum erro de JavaScript ou de CSP no
    console, fora as respostas de erro provocadas de propósito (ERROS_ESPERADOS).
    """
    contexto = navegador.new_context(
        base_url=servidor.url, viewport={"width": 1100, "height": 900}, accept_downloads=True
    )
    aba = contexto.new_page()
    aba.set_default_timeout(ESPERA_PADRAO)
    expect.set_options(timeout=ESPERA_PADRAO)
    # Códigos de erro que só ESTE teste provoca (@pytest.mark.aceita_erro_http).
    marcador = request.node.get_closest_marker("aceita_erro_http")
    erro_aceito = f"the server responded with a status of {marcador.args[0]} " if marcador else None
    erros = []
    aba.on("pageerror", lambda erro: erros.append(str(erro)))
    aba.on(
        "console",
        lambda msg: erros.append(msg.text)
        if msg.type == "error"
        and not ERROS_ESPERADOS.match(msg.text)
        and not (erro_aceito and erro_aceito in msg.text)
        else None,
    )
    yield aba
    contexto.close()
    assert not erros, f"erros no console do navegador: {erros}"


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _esperar_o_servidor_subir(url: str, processo: subprocess.Popen, arquivo_de_log: Path) -> None:
    limite = time.monotonic() + 30
    while time.monotonic() < limite:
        if processo.poll() is not None:
            raise RuntimeError(f"o servidor não subiu:\n{arquivo_de_log.read_text(encoding='utf-8')}")
        try:
            with urllib.request.urlopen(f"{url}/saude", timeout=1):
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError("o servidor não respondeu em 30 segundos")
