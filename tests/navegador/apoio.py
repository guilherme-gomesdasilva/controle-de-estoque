"""Ajudantes dos testes no navegador: dados de login, o servidor do teste e atalhos."""

from dataclasses import dataclass

from playwright.sync_api import Page, expect
from sqlalchemy import Engine
from sqlalchemy.orm import Session

USUARIA = "ana"
SENHA = "senha-da-ana-123"
# Nome com HTML de propósito: a tela precisa mostrá-lo como texto, nunca como HTML.
NOME_DA_USUARIA = "Ana <b>Souza</b>"

# Quanto o Playwright espera (ms) por algo aparecer antes de dar o teste como falho.
ESPERA_PADRAO = 10_000


@dataclass
class Servidor:
    url: str  # ex.: http://localhost:8123
    engine: Engine  # o mesmo banco que o servidor usa, para preparar dados

    def sessao(self) -> Session:
        """Sessão no banco do servidor, para preparar dados antes de abrir a tela."""
        return Session(self.engine)


def entrar(pagina: Page) -> None:
    """Faz login como a usuária "ana" e espera a página inicial abrir."""
    pagina.goto("/login.html")
    pagina.fill("#nome_usuario", USUARIA)
    pagina.fill("#senha", SENHA)
    pagina.click("#botao-entrar")
    pagina.wait_for_url("**/")
    expect(pagina.locator("main")).to_be_visible()


def abrir(pagina: Page, endereco: str) -> None:
    """Abre uma página interna (já logado) e espera o conteúdo aparecer."""
    pagina.goto(endereco)
    expect(pagina.locator("main")).to_be_visible()
