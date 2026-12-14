"""Tratamento de erros da API: mensagens seguras, sem vazar detalhe interno."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from google.genai import errors as genai_errors

logger = logging.getLogger(__name__)

PROVIDER_ERROR_MESSAGE = "Falha no provedor do LLM."


def register_error_handlers(app: FastAPI) -> None:
    """Registra os handlers de exceção na aplicação."""

    @app.exception_handler(genai_errors.APIError)
    async def provider_error(_: Request, exc: genai_errors.APIError) -> JSONResponse:
        """Erro do provedor, não do cliente: responde 502 e registra o detalhe só no log."""
        logger.error("Falha no provedor do LLM: %s", exc)
        return JSONResponse(status_code=502, content={"error": PROVIDER_ERROR_MESSAGE})
