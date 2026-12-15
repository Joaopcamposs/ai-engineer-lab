"""Rotas da fase 1: os três modos de chamar o LLM (texto, estruturado e streaming)."""

import logging
from collections.abc import Iterator

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from google.genai import errors as genai_errors

from lab.deps import LLMDep
from lab.errors import PROVIDER_ERROR_MESSAGE
from lab.prompts import DEFAULT_SYSTEM_PROMPT, EXTRACTION_SYSTEM_PROMPT
from lab.schemas import (
    AskRequest,
    AskResponse,
    ErrorResponse,
    ExtractionRequest,
    VacationDraft,
    VacationRequest,
)
from lab.sse import SseEvent, sse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1", tags=["llm"])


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
    return AskResponse.model_validate(answer)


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
                yield sse({"text": chunk})
            yield sse({}, SseEvent.DONE)
        except genai_errors.APIError as exc:
            logger.error("Falha no provedor durante o streaming: %s", exc)
            yield sse({"error": PROVIDER_ERROR_MESSAGE}, SseEvent.ERROR)

    return StreamingResponse(events(), media_type="text/event-stream")


@router.post(
    "/extract-vacation",
    response_model=VacationRequest,
    responses={422: {"model": ErrorResponse}, 502: {"model": ErrorResponse}},
    summary="Extrai um pedido de férias de texto livre",
    description=(
        "Saída estruturada: o modelo responde em JSON validado pelo schema `VacationRequest`. "
        "Se o texto não trouxer nome, dias e data de início, responde 422 em vez de inventar."
    ),
)
def post_extract_vacation(body: ExtractionRequest, llm: LLMDep) -> VacationRequest:
    """Transforma texto livre em um pedido de férias tipado; dado ausente vira 422."""
    draft = llm.ask_structured(body.text, VacationDraft, system=EXTRACTION_SYSTEM_PROMPT)
    if draft.name is None or draft.days is None or draft.start_date is None:
        raise HTTPException(status_code=422, detail="O texto não descreve um pedido de férias.")
    return VacationRequest(name=draft.name, days=draft.days, start_date=draft.start_date)
