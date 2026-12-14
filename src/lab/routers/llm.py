"""Rotas da fase 1: os três modos de chamar o LLM (texto, estruturado e streaming)."""

import json
import logging
from collections.abc import Iterator
from dataclasses import asdict
from enum import StrEnum

from fastapi import APIRouter
from fastapi.responses import StreamingResponse
from google.genai import errors as genai_errors

from lab.deps import LLMDep
from lab.errors import PROVIDER_ERROR_MESSAGE
from lab.prompts import DEFAULT_SYSTEM_PROMPT
from lab.schemas import (
    AskRequest,
    AskResponse,
    ErrorResponse,
    ExtractionRequest,
    VacationRequest,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["llm"])


class StreamEvent(StrEnum):
    """Eventos SSE além dos pedaços de texto (que vão como `data:` sem nome)."""

    DONE = "done"
    ERROR = "error"


def _sse(data: dict[str, str], event: StreamEvent | None = None) -> str:
    """Formata um evento Server-Sent Events."""
    head = f"event: {event}\n" if event else ""
    return f"{head}data: {json.dumps(data, ensure_ascii=False)}\n\n"


@router.post(
    "/ask",
    response_model=AskResponse,
    responses={502: {"model": ErrorResponse}},
    summary="Pergunta com resposta completa",
    description=(
        "Envia uma pergunta ao modelo e devolve o texto com tokens, latência e motivo de parada."
    ),
)
def post_ask(body: AskRequest, llm: LLMDep) -> AskResponse:
    """Chama o modelo uma vez e devolve a resposta inteira."""
    answer = llm.ask(
        body.question,
        system=body.system or DEFAULT_SYSTEM_PROMPT,
        temperature=body.temperature,
        max_tokens=body.max_tokens,
    )
    return AskResponse(**asdict(answer), total_tokens=answer.total_tokens)


@router.post(
    "/ask/stream",
    summary="Pergunta com resposta em streaming (SSE)",
    description=(
        "Devolve a resposta aos poucos como Server-Sent Events: `data` com cada pedaço, "
        "`event: done` ao terminar e `event: error` se o provedor falhar no meio."
    ),
)
def post_ask_stream(body: AskRequest, llm: LLMDep) -> StreamingResponse:
    """Repassa os pedaços do modelo ao cliente assim que chegam."""

    def events() -> Iterator[str]:
        """Gera os eventos SSE; falha do provedor vira evento, pois o status já foi enviado."""
        try:
            for chunk in llm.ask_stream(
                body.question,
                system=body.system or DEFAULT_SYSTEM_PROMPT,
                temperature=body.temperature,
            ):
                yield _sse({"text": chunk})
            yield _sse({}, StreamEvent.DONE)
        except genai_errors.APIError as exc:
            logger.error("Falha no provedor durante o streaming: %s", exc)
            yield _sse({"error": PROVIDER_ERROR_MESSAGE}, StreamEvent.ERROR)

    return StreamingResponse(events(), media_type="text/event-stream")


@router.post(
    "/extract-vacation",
    response_model=VacationRequest,
    responses={502: {"model": ErrorResponse}},
    summary="Extrai um pedido de férias de texto livre",
    description=(
        "Saída estruturada: o modelo responde em JSON validado pelo schema `VacationRequest`."
    ),
)
def post_extract_vacation(body: ExtractionRequest, llm: LLMDep) -> VacationRequest:
    """Transforma texto livre em um pedido de férias tipado."""
    return llm.ask_structured(body.text, VacationRequest)
