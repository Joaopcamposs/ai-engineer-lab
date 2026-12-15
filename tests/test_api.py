"""Testes da API (fase 1): contratos, erros e o front servido na raiz."""

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors
from pydantic import BaseModel

from lab.schemas import VacationDraft
from tests.conftest import FakeModels


def test_health(client: TestClient) -> None:
    assert client.get("/health").json() == {"status": "ok", "model": "fake-model"}


def test_ask(client: TestClient, models: FakeModels) -> None:
    res = client.post("/v1/ask", json={"question": "oi", "temperature": 0.1})
    assert res.status_code == 200
    body = res.json()
    assert body["text"] == "ola"
    assert body["total_tokens"] == 6
    assert body["stop_reason"] == "STOP"
    assert models.calls[0].config.system_instruction  # system padrão aplicado


@pytest.mark.parametrize(
    "payload", [{"question": ""}, {"question": "x", "temperature": 5}, {"question": "x" * 4001}]
)
def test_ask_rejects_invalid_input(client: TestClient, payload: dict[str, object]) -> None:
    assert client.post("/v1/ask", json=payload).status_code == 422


def test_extract_vacation(client: TestClient, models: FakeModels) -> None:
    parsed: BaseModel = VacationDraft(name="Ana", days=10, start_date="2027-03-15")
    models.parsed = parsed
    res = client.post("/v1/extract-vacation", json={"text": "Ana quer 10 dias em 15/03/2027"})
    assert res.json() == {"name": "Ana", "days": 10, "start_date": "2027-03-15"}


@pytest.mark.parametrize(
    "draft",
    [
        VacationDraft(name=None, days=None, start_date=None),
        VacationDraft(name="Ana", days=None, start_date="2027-03-15"),
    ],
)
def test_extract_vacation_without_enough_data_is_422(
    client: TestClient, models: FakeModels, draft: VacationDraft
) -> None:
    """Regressão: texto sem pedido de férias devolvia dados inventados."""
    models.parsed = draft
    res = client.post("/v1/extract-vacation", json={"text": "Qual o horário do almoço?"})
    assert res.status_code == 422
    assert res.json() == {"error": "O texto não descreve um pedido de férias."}


def test_stream_sse(client: TestClient) -> None:
    res = client.post("/v1/ask/stream", json={"question": "oi"})
    assert res.headers["content-type"].startswith("text/event-stream")
    assert 'data: {"text": "a"}' in res.text
    assert "event: done" in res.text


def test_provider_error_becomes_502_without_leaking_detail(
    client: TestClient, models: FakeModels
) -> None:
    models.error = genai_errors.APIError(500, {"error": {"message": "segredo interno"}})
    res = client.post("/v1/ask", json={"question": "oi"})
    assert res.status_code == 502
    assert res.json() == {"error": "Falha no provedor do LLM."}
    assert "segredo" not in res.text


def test_stream_provider_error_becomes_error_event(client: TestClient, models: FakeModels) -> None:
    models.error = genai_errors.APIError(500, {"error": {"message": "segredo interno"}})
    res = client.post("/v1/ask/stream", json={"question": "oi"})
    assert "event: error" in res.text
    assert "segredo" not in res.text


def test_front_is_served_at_root(client: TestClient) -> None:
    res = client.get("/")
    assert res.status_code == 200
    assert "text/html" in res.headers["content-type"]
    assert "Lana" in res.text


@pytest.mark.parametrize(
    "path",
    [
        "/style.css",
        "/app.js",
        "/manifest.webmanifest",
        "/brand/logo.svg",
        "/brand/icon-192.png",
        "/brand/apple-touch-icon.png",
        "/brand/favicon-32.png",
    ],
)
def test_static_files_exist(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 200


def test_front_does_not_hide_the_api(client: TestClient) -> None:
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/docs").status_code == 200
    assert client.get("/does-not-exist").status_code == 404
