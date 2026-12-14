"""Identificador de requisição: aparece no header de resposta e nos logs de acesso."""

import logging
import uuid
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response

logger = logging.getLogger(__name__)

HEADER = "X-Request-ID"


def register_request_id(app: FastAPI) -> None:
    """Dá um id a cada requisição (aproveita o do cliente, se vier) e o devolve no header."""

    @app.middleware("http")
    async def add_request_id(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Propaga o id; sem ele, o log de uma falha não se liga à requisição do cliente."""
        request_id = request.headers.get(HEADER) or uuid.uuid4().hex
        response = await call_next(request)
        response.headers[HEADER] = request_id
        if response.status_code >= 500:
            logger.error(
                "%s %s -> %s [%s]",
                request.method,
                request.url.path,
                response.status_code,
                request_id,
            )
        return response
