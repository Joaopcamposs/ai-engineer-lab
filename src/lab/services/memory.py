"""Fase 2: memória da conversa.

O LLM não guarda nada entre chamadas: ele só "sabe" o que enviamos. A memória é um histórico
que o NOSSO código guarda e reenvia a cada turno. Fica em RAM de propósito (some ao reiniciar);
a persistência de verdade vem em fases seguintes.
"""

import threading
import time
import uuid
from dataclasses import dataclass, field
from enum import StrEnum

from google.genai import types


class Role(StrEnum):
    """Quem disse a mensagem, com os mesmos valores que o Gemini espera."""

    USER = "user"
    MODEL = "model"


@dataclass(slots=True)
class Message:
    """Uma fala da conversa."""

    role: Role
    text: str


@dataclass(slots=True)
class Session:
    """Estado de uma conversa: mensagens recentes e o resumo das antigas."""

    id: str
    owner_id: str
    messages: list[Message] = field(default_factory=list)
    summary: str = ""
    summaries_done: int = 0
    last_used: float = field(default_factory=time.monotonic)
    # Um turno por vez: duas mensagens simultâneas embaralhariam o histórico.
    lock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def estimated_tokens(self) -> int:
        """Tamanho aproximado do contexto (resumo + mensagens)."""
        return estimate_tokens(self.summary) + sum(estimate_tokens(m.text) for m in self.messages)

    def to_contents(self) -> list[types.Content]:
        """Mensagens no formato do SDK do Gemini."""
        return [
            types.Content(role=m.role.value, parts=[types.Part(text=m.text)]) for m in self.messages
        ]


def estimate_tokens(text: str) -> int:
    """Estimativa grosseira (~4 caracteres por token), suficiente para decidir quando resumir."""
    return max(1, len(text) // 4) if text else 0


class SessionStore:
    """Guarda as sessões em memória; ao passar do máximo, descarta a menos usada."""

    def __init__(self, max_sessions: int) -> None:
        """Define quantas sessões cabem antes de descartar a mais antiga."""
        self._max_sessions = max_sessions
        self._sessions: dict[str, Session] = {}
        self._lock = threading.Lock()

    def create(self, owner_id: str) -> Session:
        """Abre uma sessão do usuário `owner_id`, liberando espaço se o limite foi atingido."""
        with self._lock:
            if len(self._sessions) >= self._max_sessions:
                oldest = min(self._sessions.values(), key=lambda s: s.last_used)
                del self._sessions[oldest.id]
            session = Session(id=uuid.uuid4().hex, owner_id=owner_id)
            self._sessions[session.id] = session
            return session

    def get(self, session_id: str) -> Session | None:
        """Busca uma sessão e marca o uso, ou devolve None se não existir."""
        with self._lock:
            session = self._sessions.get(session_id)
            if session:
                session.last_used = time.monotonic()
            return session

    def delete(self, session_id: str) -> bool:
        """Apaga a sessão; devolve se ela existia."""
        with self._lock:
            return self._sessions.pop(session_id, None) is not None
