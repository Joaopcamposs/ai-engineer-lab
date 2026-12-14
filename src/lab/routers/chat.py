"""Rotas da fase 2: conversa com memória (histórico por sessão e janela de contexto)."""

import logging
from collections.abc import AsyncIterator
from typing import Any

from anyio import to_thread
from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse
from google.genai import errors as genai_errors

from lab.deps import ConversationDep
from lab.errors import PROVIDER_ERROR_MESSAGE
from lab.schemas import (
    ChatRequest,
    ChatResponse,
    ContextOut,
    ErrorResponse,
    HistoryResponse,
    MessageOut,
)
from lab.services.conversation import StreamChunk, StreamFinished, StreamStarted
from lab.sse import SseEvent, sse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/v1/chat", tags=["chat"])

ERROR_BODY: dict[str, Any] = {"model": ErrorResponse}


@router.post(
    "",
    response_model=ChatResponse,
    responses={404: ERROR_BODY, 409: ERROR_BODY, 502: ERROR_BODY},
    summary="Mensagem em uma conversa com memória",
    description=(
        "Sem `session_id` abre uma conversa nova e devolve o id; com ele, o modelo lembra do que "
        "já foi dito. Quando o contexto passa do limite, as mensagens antigas viram um resumo."
    ),
)
def post_chat(body: ChatRequest, conversation: ConversationDep) -> ChatResponse:
    """Responde uma mensagem usando o histórico da sessão."""
    turn = conversation.reply(
        body.message, body.session_id, system=body.system, temperature=body.temperature
    )
    answer = turn.answer
    return ChatResponse(
        session_id=turn.session_id,
        text=answer.text,
        model=answer.model,
        input_tokens=answer.input_tokens,
        output_tokens=answer.output_tokens,
        reasoning_tokens=answer.reasoning_tokens,
        total_tokens=answer.total_tokens,
        latency_s=answer.latency_s,
        stop_reason=answer.stop_reason,
        context=ContextOut.model_validate(turn.context),
    )


@router.post(
    "/stream",
    responses={404: ERROR_BODY, 409: ERROR_BODY},
    summary="Mensagem com memória e resposta em streaming (SSE)",
    description=(
        "Eventos: `event: session` (id da sessão), `data` com cada pedaço de texto, "
        "`event: done` (estado do contexto) e `event: error` se o provedor falhar no meio."
    ),
)
def post_chat_stream(body: ChatRequest, conversation: ConversationDep) -> StreamingResponse:
    """Repassa os pedaços da resposta; sessão inexistente ou ocupada falha antes do stream."""
    stream = conversation.reply_stream(
        body.message, body.session_id, system=body.system, temperature=body.temperature
    )

    async def events() -> AsyncIterator[str]:
        """Converte os eventos do serviço em SSE; falha do provedor vira evento `error`.

        Cada `next` roda em thread (o cliente do LLM é síncrono). O `finally` fecha o gerador
        mesmo se o cliente abortar, senão a sessão ficaria travada para sempre.
        """
        try:
            while (event := await to_thread.run_sync(next, stream, None)) is not None:
                match event:
                    case StreamStarted(session_id=session_id):
                        yield sse({"session_id": session_id}, SseEvent.SESSION)
                    case StreamChunk(text=text):
                        yield sse({"text": text})
                    case StreamFinished(context=context):
                        yield sse(
                            {"context": ContextOut.model_validate(context).model_dump()},
                            SseEvent.DONE,
                        )
        except genai_errors.APIError as exc:
            logger.error("Falha no provedor durante o streaming: %s", exc)
            yield sse({"error": PROVIDER_ERROR_MESSAGE}, SseEvent.ERROR)
        finally:
            stream.close()

    return StreamingResponse(events(), media_type="text/event-stream")


@router.get(
    "/{session_id}",
    response_model=HistoryResponse,
    responses={404: ERROR_BODY},
    summary="Histórico de uma conversa",
    description="Devolve as mensagens recentes, o resumo (se houver) e o uso do contexto.",
)
def get_chat(session_id: str, conversation: ConversationDep) -> HistoryResponse:
    """Permite restaurar a tela de uma conversa existente."""
    session = conversation.get_session(session_id)
    return HistoryResponse(
        session_id=session.id,
        messages=[MessageOut(role=m.role.value, text=m.text) for m in session.messages],
        summary=session.summary,
        context=ContextOut.model_validate(conversation.context_info(session)),
    )


@router.delete(
    "/{session_id}",
    status_code=204,
    summary="Apaga uma conversa",
    description="Remove o histórico da sessão. Idempotente: apagar o que não existe também dá 204.",
)
def delete_chat(session_id: str, conversation: ConversationDep) -> Response:
    """Esquece a conversa."""
    conversation.delete_session(session_id)
    return Response(status_code=204)
