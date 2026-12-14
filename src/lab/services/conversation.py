"""Fase 2: conversa com histórico, janela de contexto e resumo.

Fluxo de um turno:
  1. acrescenta a fala do usuário ao histórico
  2. se o histórico passou do limite de tokens, resume as mensagens antigas
  3. envia o resumo (no system prompt) e as mensagens recentes ao modelo
  4. guarda a resposta; se algo falhar, desfaz o passo 1 para o usuário poder tentar de novo
"""

import logging
from collections.abc import Generator
from dataclasses import dataclass

from google.genai import errors as genai_errors

from lab.prompts import DEFAULT_SYSTEM_PROMPT, SUMMARY_SYSTEM_PROMPT, with_grounding
from lab.services.llm import LLM, Answer
from lab.services.memory import Message, Role, Session, SessionStore

logger = logging.getLogger(__name__)


class SessionNotFoundError(Exception):
    """A sessão informada não existe (expirou, foi apagada ou o servidor reiniciou)."""


class SessionBusyError(Exception):
    """A sessão já está processando outra mensagem."""


@dataclass(frozen=True, slots=True)
class ContextInfo:
    """Quanto da janela de contexto a conversa já usa."""

    messages: int
    estimated_tokens: int
    limit_tokens: int
    summary_active: bool
    summaries_done: int


@dataclass(frozen=True, slots=True)
class Turn:
    """Resultado de um turno: a sessão, a resposta do modelo e o estado do contexto."""

    session_id: str
    answer: Answer
    context: ContextInfo


@dataclass(frozen=True, slots=True)
class StreamChunk:
    """Pedaço de texto de uma resposta em streaming."""

    text: str


@dataclass(frozen=True, slots=True)
class StreamStarted:
    """Primeiro evento do stream: informa a sessão (nova ou existente)."""

    session_id: str


@dataclass(frozen=True, slots=True)
class StreamFinished:
    """Último evento de um stream concluído, com o estado do contexto."""

    context: ContextInfo


type StreamEvent = StreamStarted | StreamChunk | StreamFinished


class ConversationService:
    """Orquestra os turnos de uma conversa sobre o `LLM` e o `SessionStore`."""

    def __init__(
        self,
        llm: LLM,
        store: SessionStore,
        limit_tokens: int,
        keep_messages: int,
    ) -> None:
        """Recebe as dependências e a política de janela (limite de tokens e quantas manter)."""
        self._llm = llm
        self._store = store
        self._limit_tokens = limit_tokens
        self._keep_messages = keep_messages

    def get_session(self, session_id: str, owner_id: str) -> Session:
        """Busca a sessão de `owner_id`; a de outro usuário é tratada como inexistente."""
        session = self._store.get(session_id)
        if session is None or session.owner_id != owner_id:
            raise SessionNotFoundError(session_id)
        return session

    def delete_session(self, session_id: str, owner_id: str) -> bool:
        """Apaga a sessão de `owner_id`; devolve se ela existia (a dos outros não é tocada)."""
        session = self._store.get(session_id)
        if session is None or session.owner_id != owner_id:
            return False
        return self._store.delete(session_id)

    def context_info(self, session: Session) -> ContextInfo:
        """Descreve o uso da janela de contexto da sessão."""
        return ContextInfo(
            messages=len(session.messages),
            estimated_tokens=session.estimated_tokens(),
            limit_tokens=self._limit_tokens,
            summary_active=bool(session.summary),
            summaries_done=session.summaries_done,
        )

    def reply(
        self,
        text: str,
        owner_id: str,
        session_id: str | None = None,
        system: str | None = None,
        temperature: float = 0.7,
        grounding: str | None = None,
    ) -> Turn:
        """Responde uma mensagem lembrando da conversa; sem `session_id` abre uma sessão.

        `grounding` são dados de RH já autorizados, válidos só para este turno: entram no system
        prompt e não no histórico (que é reenviado e resumido).
        """
        session = self._open(owner_id, session_id)
        entry = Message(Role.USER, text)
        session.messages.append(entry)
        succeeded = False
        try:
            self._compress(session)
            answer = self._llm.ask(
                session.to_contents(),
                system=self._system_prompt(session, system, grounding),
                temperature=temperature,
            )
            if answer.text.strip():
                session.messages.append(Message(Role.MODEL, answer.text))
                succeeded = True
            return Turn(session.id, answer, self.context_info(session))
        finally:
            self._close(session, entry, succeeded)

    def reply_stream(
        self,
        text: str,
        owner_id: str,
        session_id: str | None = None,
        system: str | None = None,
        temperature: float = 0.7,
        grounding: str | None = None,
    ) -> Generator[StreamEvent]:
        """Como `reply`, mas entrega a resposta em pedaços. Falha do provedor propaga.

        A sessão é aberta já na chamada (e não no primeiro `next`), para que sessão inexistente
        ou ocupada virem erro HTTP antes de o stream começar.
        """
        session = self._open(owner_id, session_id)
        return self._stream(session, text, system, temperature, grounding)

    def _stream(
        self,
        session: Session,
        text: str,
        system: str | None,
        temperature: float,
        grounding: str | None,
    ) -> Generator[StreamEvent]:
        """Gera os eventos do turno; a fala do usuário só fica se a resposta chegar."""
        entry = Message(Role.USER, text)
        session.messages.append(entry)
        succeeded = False
        try:
            yield StreamStarted(session.id)
            self._compress(session)
            parts: list[str] = []
            for chunk in self._llm.ask_stream(
                session.to_contents(),
                system=self._system_prompt(session, system, grounding),
                temperature=temperature,
            ):
                parts.append(chunk)
                yield StreamChunk(chunk)
            full = "".join(parts)
            if full.strip():
                session.messages.append(Message(Role.MODEL, full))
                succeeded = True
            yield StreamFinished(self.context_info(session))
        finally:
            # Também roda se o cliente abortar o stream (o gerador é fechado).
            self._close(session, entry, succeeded)

    def _open(self, owner_id: str, session_id: str | None) -> Session:
        """Obtém (ou cria) a sessão do usuário e a trava para este turno."""
        session = (
            self.get_session(session_id, owner_id) if session_id else self._store.create(owner_id)
        )
        if not session.lock.acquire(blocking=False):
            raise SessionBusyError(session.id)
        return session

    @staticmethod
    def _close(session: Session, entry: Message, succeeded: bool) -> None:
        """Libera a trava; se o turno não deu certo, remove a fala do usuário do histórico."""
        if not succeeded and entry in session.messages:
            session.messages.remove(entry)
        session.lock.release()

    def _compress(self, session: Session) -> None:
        """Se o contexto passou do limite, troca as mensagens antigas por um resumo."""
        if session.estimated_tokens() <= self._limit_tokens:
            return
        cut = len(session.messages) - self._keep_messages
        # O que sobra precisa começar por uma fala do usuário.
        while cut > 0 and session.messages[cut].role != Role.USER:
            cut -= 1
        if cut <= 0:
            return
        transcript = "\n".join(
            f"{'Usuário' if m.role == Role.USER else 'Lana'}: {m.text}"
            for m in session.messages[:cut]
        )
        if session.summary:
            transcript = f"Resumo anterior: {session.summary}\n\nNovas mensagens:\n{transcript}"
        try:
            summary = self._llm.ask(
                transcript, system=SUMMARY_SYSTEM_PROMPT, temperature=0
            ).text.strip()
        except genai_errors.APIError:
            logger.warning("Falha ao resumir; mantendo o histórico completo neste turno.")
            return
        if not summary:
            return
        session.summary = summary
        session.summaries_done += 1
        del session.messages[:cut]

    @staticmethod
    def _system_prompt(session: Session, system: str | None, grounding: str | None) -> str:
        """System prompt do turno: base, dados de RH autorizados e resumo, quando existem."""
        base = system or DEFAULT_SYSTEM_PROMPT
        if grounding:
            base = with_grounding(base, grounding)
        if session.summary:
            return f"{base}\n\nResumo da conversa até aqui:\n{session.summary}"
        return base
