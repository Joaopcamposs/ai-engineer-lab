"""Tratamento de erros da API: mensagens seguras, sem vazar detalhe interno."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from google.genai import errors as genai_errors
from starlette.exceptions import HTTPException as StarletteHTTPException

from lab.schemas import ErrorResponse, FieldError
from lab.services.conversation import SessionBusyError, SessionNotFoundError
from lab.services.hr import EmployeeNotFoundError, ForbiddenError, UnauthenticatedError

logger = logging.getLogger(__name__)

PROVIDER_ERROR_MESSAGE = "Falha no provedor do LLM."


def register_error_handlers(app: FastAPI) -> None:
    """Registra os handlers de exceção na aplicação."""

    @app.exception_handler(genai_errors.APIError)
    async def provider_error(_: Request, exc: genai_errors.APIError) -> JSONResponse:
        """Erro do provedor, não do cliente: responde 502 e registra o detalhe só no log."""
        logger.error("Falha no provedor do LLM: %s", exc)
        return JSONResponse(status_code=502, content={"error": PROVIDER_ERROR_MESSAGE})

    @app.exception_handler(SessionNotFoundError)
    async def session_not_found(_: Request, exc: SessionNotFoundError) -> JSONResponse:
        """Sessão desconhecida: o cliente deve abrir uma conversa nova."""
        return JSONResponse(status_code=404, content={"error": "Sessão não encontrada."})

    @app.exception_handler(SessionBusyError)
    async def session_busy(_: Request, exc: SessionBusyError) -> JSONResponse:
        """Outra mensagem da mesma sessão ainda está sendo respondida."""
        return JSONResponse(
            status_code=409, content={"error": "A conversa está respondendo outra mensagem."}
        )

    @app.exception_handler(UnauthenticatedError)
    async def unauthenticated(_: Request, exc: UnauthenticatedError) -> JSONResponse:
        """Sem `X-User-Id` válido."""
        return JSONResponse(status_code=401, content={"error": "Usuário não identificado."})

    @app.exception_handler(ForbiddenError)
    async def forbidden(_: Request, exc: ForbiddenError) -> JSONResponse:
        """O usuário existe, mas não pode ver o funcionário pedido."""
        return JSONResponse(status_code=403, content={"error": "Sem acesso a este funcionário."})

    @app.exception_handler(EmployeeNotFoundError)
    async def employee_not_found(_: Request, exc: EmployeeNotFoundError) -> JSONResponse:
        """Funcionário inexistente."""
        return JSONResponse(status_code=404, content={"error": "Funcionário não encontrado."})

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        """Requisição inválida: lista os campos com problema, sem devolver os valores enviados."""
        details = [
            FieldError(field=".".join(str(part) for part in err["loc"]), message=err["msg"])
            for err in exc.errors()
        ]
        body = ErrorResponse(error="Requisição inválida.", details=details)
        return JSONResponse(status_code=422, content=body.model_dump())

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        """Rota inexistente, método errado etc.: mesmo formato `{"error": ...}` do resto da API."""
        body = ErrorResponse(error=str(exc.detail))
        return JSONResponse(
            status_code=exc.status_code,
            content=body.model_dump(exclude_none=True),
            headers=exc.headers,
        )
