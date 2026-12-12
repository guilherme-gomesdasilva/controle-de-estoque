"""Tabela de usuários (quem pode entrar no sistema)."""

from datetime import datetime

from sqlalchemy import String, true
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.tipos import DataHoraUTC, agora_utc


class Usuario(Base):
    __tablename__ = "usuarios"
    # No SQLite, sem isto, o id de um usuário apagado pode ser reaproveitado
    # pelo próximo usuário criado, e um cookie antigo passaria a valer para a
    # pessoa nova. Com AUTOINCREMENT, um id nunca se repete. (O PostgreSQL já
    # funciona assim; esta opção só tem efeito no SQLite.)
    __table_args__ = {"sqlite_autoincrement": True}

    id: Mapped[int] = mapped_column(primary_key=True)

    # Login usado para entrar no sistema. Único: dois usuários não podem ter o mesmo.
    nome_usuario: Mapped[str] = mapped_column(String(50), unique=True)

    # Nome exibido nas telas e no histórico ("quem fez a movimentação").
    nome: Mapped[str] = mapped_column(String(100))

    # Só o hash da senha. A senha em texto puro nunca é guardada.
    senha_hash: Mapped[str] = mapped_column(String(255))

    # Usuário desativado não consegue entrar, mas continua no histórico.
    # default: valor usado pelo Python; server_default: valor usado pelo banco.
    ativo: Mapped[bool] = mapped_column(default=True, server_default=true())

    criado_em: Mapped[datetime] = mapped_column(DataHoraUTC(), default=agora_utc)

    def __repr__(self) -> str:
        return f"<Usuario id={self.id} nome_usuario={self.nome_usuario!r}>"
