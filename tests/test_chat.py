"""Testes da conversa com memória (fase 2): histórico, isolamento, resumo e consistência."""

import os
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors

from lab.main import create_app
from lab.prompts import SUMMARY_SYSTEM_PROMPT
from lab.services.conversation import ConversationService, SessionBusyError, StreamStarted
from lab.services.llm import LLM
from lab.services.memory import SessionStore
from lab.settings import Settings
from tests.conftest import DEFAULT_USER, USER_HEADER, FakeModels


def chat(client: TestClient, message: str, session_id: str | None = None) -> dict:
    """Envia uma mensagem e devolve o corpo da resposta."""
    res = client.post("/v1/chat", json={"message": message, "session_id": session_id})
    assert res.status_code == 200, res.text
    return res.json()


def texts(contents: list) -> list[str]:
    """Textos de um histórico no formato do SDK."""
    return [c.parts[0].text for c in contents]


def test_follow_up_sends_the_whole_history(client: TestClient, models: FakeModels) -> None:
    first = chat(client, "Meu nome é Carla")
    chat(client, "Qual é a minha cor favorita?", first["session_id"])
    assert texts(models.calls[-1].contents) == [
        "Meu nome é Carla",
        "ola",
        "Qual é a minha cor favorita?",
    ]


def test_sessions_are_isolated(client: TestClient, models: FakeModels) -> None:
    chat(client, "segredo da sessão A")
    chat(client, "oi da sessão B")
    assert texts(models.calls[-1].contents) == ["oi da sessão B"]


def test_unknown_session_is_404(client: TestClient) -> None:
    res = client.post("/v1/chat", json={"message": "oi", "session_id": "nao-existe"})
    assert res.status_code == 404
    assert client.get("/v1/chat/nao-existe").status_code == 404
    stream = client.post("/v1/chat/stream", json={"message": "oi", "session_id": "nao-existe"})
    assert stream.status_code == 404


def test_history_endpoint_restores_the_conversation(client: TestClient) -> None:
    first = chat(client, "oi")
    body = client.get(f"/v1/chat/{first['session_id']}").json()
    assert [(m["role"], m["text"]) for m in body["messages"]] == [("user", "oi"), ("model", "ola")]
    assert body["context"]["messages"] == 2


def test_delete_forgets_the_conversation(client: TestClient) -> None:
    session_id = chat(client, "oi")["session_id"]
    assert client.delete(f"/v1/chat/{session_id}").status_code == 204
    assert client.get(f"/v1/chat/{session_id}").status_code == 404
    assert client.delete(f"/v1/chat/{session_id}").status_code == 204  # idempotente


def test_old_messages_become_a_summary_over_the_limit(
    small_client: TestClient, models: FakeModels
) -> None:
    session_id = None
    for n in range(5):
        body = chat(small_client, f"mensagem número {n} com algum texto", session_id)
        session_id = body["session_id"]
    assert body["context"]["summary_active"] is True
    assert body["context"]["summaries_done"] >= 1
    history = small_client.get(f"/v1/chat/{session_id}").json()
    assert history["summary"] == "resumo da conversa"
    assert len(history["messages"]) < 10  # as antigas saíram do histórico
    summary_calls = [
        c for c in models.calls if c.config.system_instruction == SUMMARY_SYSTEM_PROMPT
    ]
    assert summary_calls
    # O resumo vai no system prompt das chamadas seguintes.
    assert "resumo da conversa" in str(models.calls[-1].config.system_instruction)


def test_failed_turn_does_not_pollute_the_history(client: TestClient, models: FakeModels) -> None:
    session_id = chat(client, "oi")["session_id"]
    models.error = genai_errors.APIError(500, {"error": {"message": "x"}})
    res = client.post("/v1/chat", json={"message": "vai falhar", "session_id": session_id})
    assert res.status_code == 502
    models.error = None
    history = client.get(f"/v1/chat/{session_id}").json()
    assert [m["text"] for m in history["messages"]] == ["oi", "ola"]


def test_empty_answer_does_not_pollute_the_history(client: TestClient, models: FakeModels) -> None:
    models.text = ""
    session_id = chat(client, "oi")["session_id"]
    assert client.get(f"/v1/chat/{session_id}").json()["messages"] == []


def test_busy_session_is_409(client: TestClient, conversation: ConversationService) -> None:
    session_id = chat(client, "oi")["session_id"]
    session = conversation.get_session(session_id, "ana")
    assert session.lock.acquire(blocking=False)
    try:
        res = client.post("/v1/chat", json={"message": "outra", "session_id": session_id})
        assert res.status_code == 409
    finally:
        session.lock.release()


def test_stream_emits_session_chunks_and_done(client: TestClient) -> None:
    res = client.post("/v1/chat/stream", json={"message": "oi"})
    assert res.text.startswith("event: session")
    assert 'data: {"text": "a"}' in res.text
    assert "event: done" in res.text
    session_id = res.text.split('"session_id": "')[1].split('"')[0]
    history = client.get(f"/v1/chat/{session_id}").json()
    assert [m["text"] for m in history["messages"]] == ["oi", "ab"]


def test_aborted_stream_leaves_a_consistent_unlocked_session(
    conversation: ConversationService,
) -> None:
    stream = conversation.reply_stream("oi", "ana")
    started = next(stream)
    assert isinstance(started, StreamStarted)
    session_id = started.session_id
    next(stream)  # primeiro pedaço
    stream.close()  # cliente desconectou
    assert conversation.get_session(session_id, "ana").messages == []
    conversation.reply("de novo", "ana", session_id)  # a trava foi liberada


def test_service_rejects_concurrent_turns(llm: LLM) -> None:
    conversation = ConversationService(llm, SessionStore(5), limit_tokens=1000, keep_messages=4)
    session_id = conversation.reply("oi", "ana").session_id
    session = conversation.get_session(session_id, "ana")
    session.lock.acquire()
    with pytest.raises(SessionBusyError):
        conversation.reply("outra", "ana", session_id)


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("GOOGLE_API_KEY"), reason="sem GOOGLE_API_KEY")
def test_real_gemini_remembers_a_fact() -> None:
    settings = replace(Settings.from_env(), database_url="sqlite://")
    client = TestClient(create_app(settings=settings), headers={USER_HEADER: DEFAULT_USER})
    first = chat(client, "Minha cor favorita é azul. Responda só 'ok'.")
    second = chat(client, "Qual é a minha cor favorita?", first["session_id"])
    assert "azul" in second["text"].lower()
