"""Testes da fase 3: formato único de erro, CORS e id de requisição."""

from fastapi.testclient import TestClient

from lab.main import create_app
from lab.services.llm import LLM
from lab.settings import Settings


def test_validation_error_lists_fields_without_echoing_values(client: TestClient) -> None:
    res = client.post("/v1/ask", json={"question": "", "temperature": 5})
    body = res.json()
    assert res.status_code == 422
    assert body["error"] == "Requisição inválida."
    assert {d["field"] for d in body["details"]} == {"body.question", "body.temperature"}
    assert "5" not in {d["message"] for d in body["details"]}


def test_unknown_route_uses_the_same_error_shape(client: TestClient) -> None:
    res = client.get("/v1/nao-existe")
    assert res.status_code == 404
    assert set(res.json()) == {"error"}


def test_request_id_is_generated_and_echoed(client: TestClient) -> None:
    assert client.get("/health").headers["x-request-id"]
    res = client.get("/health", headers={"X-Request-ID": "abc"})
    assert res.headers["x-request-id"] == "abc"


def test_cors_only_for_configured_origins(llm: LLM) -> None:
    app = create_app(llm, Settings(cors_origins=("http://front.test",)))
    client = TestClient(app)
    allowed = client.get("/health", headers={"Origin": "http://front.test"})
    denied = client.get("/health", headers={"Origin": "http://evil.test"})
    assert allowed.headers["access-control-allow-origin"] == "http://front.test"
    assert "access-control-allow-origin" not in denied.headers


def test_no_cors_headers_by_default(client: TestClient) -> None:
    res = client.get("/health", headers={"Origin": "http://front.test"})
    assert "access-control-allow-origin" not in res.headers
