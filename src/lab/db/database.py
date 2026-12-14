"""Conexão com o banco: engine e sessões, criados na fábrica da aplicação (nunca no import)."""

from pathlib import Path

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from lab.db.tables import Base

SQLITE_PREFIX = "sqlite:///"


class Database:
    """Dono do engine. Uma instância por aplicação, guardada em `app.state`."""

    def __init__(self, url: str) -> None:
        """Abre o banco; `sqlite://` (sem arquivo) vira um banco em memória compartilhado."""
        in_memory = url in ("sqlite://", f"{SQLITE_PREFIX}:memory:")
        if url.startswith(SQLITE_PREFIX) and not in_memory:
            Path(url.removeprefix(SQLITE_PREFIX)).parent.mkdir(parents=True, exist_ok=True)
        # O servidor atende em threads diferentes; a sessão, porém, é uma por requisição.
        if in_memory:
            self.engine: Engine = create_engine(
                url, connect_args={"check_same_thread": False}, poolclass=StaticPool
            )
        else:
            self.engine = create_engine(url, connect_args={"check_same_thread": False})
        self._sessions = sessionmaker(self.engine, expire_on_commit=False)

    def create_tables(self) -> None:
        """Cria as tabelas que faltam (sem migrações: o banco de demonstração é descartável)."""
        Base.metadata.create_all(self.engine)

    def session(self) -> Session:
        """Abre uma sessão; quem chama é responsável por fechá-la (`with`)."""
        return self._sessions()
