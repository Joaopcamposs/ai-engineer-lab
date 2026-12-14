"""Rotas da fase 2: conversa com memória (histórico por sessão e janela de contexto)."""

import logging
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

from anyio import to_thread
from fastapi import APIRouter, Response
from fastapi.responses import StreamingResponse
from google.genai import errors as genai_errors

from lab.deps import ConversationDep, CurrentUserDep, HrDep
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
    responses={
        401: ERROR_BODY,
        403: ERROR_BODY,
        404: ERROR_BODY,
        409: ERROR_BODY,
        502: ERROR_BODY,
    },
    summary="Mensagem em uma conversa com memória",
    description=(
        "Sem `session_id` abre uma conversa nova e devolve o id; com ele, o modelo lembra do que "
        "já foi dito. Quando o contexto passa do limite, as mensagens antigas viram um resumo. "
        "Com `employee_id`, a Lana responde com os dados de RH daquele funcionário, se o usuário "
        "(`X-User-Id`) tiver acesso."
    ),
)
def post_chat(
    body: ChatRequest, conversation: ConversationDep, user: CurrentUserDep, hr: HrDep
) -> ChatResponse:
    """Responde uma mensagem usando o histórico da sessão e os dados de RH autorizados."""
    subject = hr.subject_for(user, body.employee_id)
    turn = conversation.reply(
        body.message,
        user.id,
        body.session_id,
        system=body.system,
        temperature=body.temperature,
        grounding=hr.grounding(user, subject, date.today()),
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
    responses={401: ERROR_BODY, 403: ERROR_BODY, 404: ERROR_BODY, 409: ERROR_BODY},
    summary="Mensagem com memória e resposta em streaming (SSE)",
    description=(
        "Eventos: `event: session` (id da sessão), `data` com cada pedaço de texto, "
        "`event: done` (estado do contexto) e `event: error` se o provedor falhar no meio."
    ),
)
def post_chat_stream(
    body: ChatRequest, conversation: ConversationDep, user: CurrentUserDep, hr: HrDep
) -> StreamingResponse:
    """Repassa os pedaços; falta de acesso, sessão inexistente ou ocupada falham antes do stream."""
    subject = hr.subject_for(user, body.employee_id)
    stream = conversation.reply_stream(
        body.message,
        user.id,
        body.session_id,
        system=body.system,
        temperature=body.temperature,
        grounding=hr.grounding(user, subject, date.today()),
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
    responses={401: ERROR_BODY, 404: ERROR_BODY},
    summary="Histórico de uma conversa",
    description=(
        "Devolve as mensagens recentes, o resumo (se houver) e o uso do contexto. "
        "Só o dono da conversa a vê; para os demais ela não existe (404)."
    ),
)
def get_chat(
    session_id: str, conversation: ConversationDep, user: CurrentUserDep
) -> HistoryResponse:
    """Permite restaurar a tela de uma conversa existente."""
    session = conversation.get_session(session_id, user.id)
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
    responses={401: ERROR_BODY},
    description=(
        "Remove o histórico da sessão. Idempotente: apagar o que não existe (ou é de outro "
        "usuário) também dá 204."
    ),
)
def delete_chat(session_id: str, conversation: ConversationDep, user: CurrentUserDep) -> Response:
    """Esquece a conversa."""
    conversation.delete_session(session_id, user.id)
    return Response(status_code=204)
