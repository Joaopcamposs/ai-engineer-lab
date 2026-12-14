"""Formatação de Server-Sent Events, compartilhada pelas rotas de streaming."""

import json
from enum import StrEnum


class SseEvent(StrEnum):
    """Eventos nomeados além dos pedaços de texto (que vão como `data:` sem nome)."""

    SESSION = "session"
    DONE = "done"
    ERROR = "error"


def sse(data: dict[str, object], event: SseEvent | None = None) -> str:
    """Formata um evento SSE; sem `event` é um evento de dados anônimo."""
    head = f"event: {event}\n" if event else ""
    return f"{head}data: {json.dumps(data, ensure_ascii=False)}\n\n"
