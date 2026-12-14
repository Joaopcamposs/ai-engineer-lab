"""Fase 4: login simulado, perfis de acesso e isolamento de conversas."""

import os
from dataclasses import replace

import pytest
from fastapi.testclient import TestClient

from lab.main import create_app
from lab.settings import Settings
from tests.conftest import USER_HEADER, FakeModels


def as_user(client: TestClient, user: str | None) -> dict[str, str]:
    return {USER_HEADER: user} if user else {}


def ask(client: TestClient, user: str, about: str | None = None, session_id: str | None = None):
    body = {"message": "qual o meu saldo?", "employee_id": about, "session_id": session_id}
    return client.post("/v1/chat", json=body, headers=as_user(client, user))


def system_prompt(models: FakeModels) -> str:
    return str(models.calls[-1].config.system_instruction)


def test_missing_or_unknown_user_is_401(client: TestClient) -> None:
    bare = TestClient(client.app)  # o `client` traz "ana" por padrão; este não traz ninguém
    for headers in ({}, {USER_HEADER: "fantasma"}):
        res = bare.get("/v1/me", headers=headers)
        assert res.status_code == 401
        assert res.json() == {"error": "Usuário não identificado."}
    assert bare.post("/v1/chat", json={"message": "oi"}).status_code == 401


def test_demo_users_is_public(client: TestClient) -> None:
    res = TestClient(client.app).get("/v1/demo-users")
    assert res.status_code == 200
    assert {"id": "helena", "name": "Helena Prado", "role": "hr"} in res.json()


def test_employee_sees_only_self(client: TestClient) -> None:
    visible = client.get("/v1/employees", headers=as_user(client, "ana")).json()
    assert [e["id"] for e in visible] == ["ana"]


def test_manager_sees_self_and_direct_reports_only(client: TestClient) -> None:
    visible = {
        e["id"] for e in client.get("/v1/employees", headers=as_user(client, "marcos")).json()
    }
    assert visible == {"marcos", "ana", "bruno", "carla"}


def test_hr_sees_everyone(client: TestClient) -> None:
    assert len(client.get("/v1/employees", headers=as_user(client, "helena")).json()) == 12


def test_employee_cannot_open_someone_else_403(client: TestClient) -> None:
    res = client.get("/v1/employees/bruno", headers=as_user(client, "ana"))
    assert res.status_code == 403
    assert res.json() == {"error": "Sem acesso a este funcionário."}


def test_manager_cannot_open_other_team_403(client: TestClient) -> None:
    assert client.get("/v1/employees/diego", headers=as_user(client, "marcos")).status_code == 403
    assert client.get("/v1/employees/bruno", headers=as_user(client, "marcos")).status_code == 200


def test_unknown_employee_is_404(client: TestClient) -> None:
    assert client.get("/v1/employees/ninguem", headers=as_user(client, "helena")).status_code == 404


def test_employee_detail_has_hour_bank_and_vacations(client: TestClient) -> None:
    body = client.get("/v1/employees/carla", headers=as_user(client, "helena")).json()
    assert body["manager_name"] == "Marcos Lima"
    assert len(body["hour_bank"]["absences"]) >= 1
    assert len(body["hour_bank"]["incomplete_days"]) >= 1
    assert len(body["vacations"]) == 2


def test_forbidden_chat_never_reaches_the_llm(client: TestClient, models: FakeModels) -> None:
    res = ask(client, "ana", about="bruno")
    assert res.status_code == 403
    assert models.calls == []


def test_chat_grounding_is_about_the_subject_only(client: TestClient, models: FakeModels) -> None:
    assert ask(client, "marcos", about="carla").status_code == 200
    prompt = system_prompt(models)
    assert "<dados_rh>" in prompt and "Carla Dias" in prompt
    assert "Bruno Alves" not in prompt and "Ana Souza" not in prompt


def test_chat_defaults_to_the_user_themself(client: TestClient, models: FakeModels) -> None:
    assert ask(client, "ana").status_code == 200
    assert "Funcionário consultado: Ana Souza" in system_prompt(models)


def test_grounding_is_not_stored_in_history(client: TestClient) -> None:
    session_id = ask(client, "ana").json()["session_id"]
    history = client.get(f"/v1/chat/{session_id}", headers=as_user(client, "ana")).json()
    assert all("dados_rh" not in m["text"] for m in history["messages"])


def test_session_belongs_to_its_owner(client: TestClient) -> None:
    session_id = ask(client, "ana").json()["session_id"]
    other = as_user(client, "bruno")
    assert client.get(f"/v1/chat/{session_id}", headers=other).status_code == 404
    assert ask(client, "bruno", session_id=session_id).status_code == 404
    assert client.delete(f"/v1/chat/{session_id}", headers=other).status_code == 204
    # a exclusão do intruso não apagou a conversa da dona
    assert client.get(f"/v1/chat/{session_id}", headers=as_user(client, "ana")).status_code == 200


def test_stream_checks_access_before_streaming(client: TestClient, models: FakeModels) -> None:
    res = client.post(
        "/v1/chat/stream",
        json={"message": "oi", "employee_id": "bruno"},
        headers=as_user(client, "ana"),
    )
    assert res.status_code == 403
    assert models.calls == []


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("GOOGLE_API_KEY"), reason="sem GOOGLE_API_KEY")
def test_real_gemini_answers_from_hr_data() -> None:
    settings = replace(Settings.from_env(), database_url="sqlite://")
    client = TestClient(create_app(settings=settings))
    body = {"message": "Qual é o meu cargo e o nome do meu gestor?"}
    res = client.post("/v1/chat", json=body, headers={USER_HEADER: "ana"})
    assert res.status_code == 200
    assert "Desenvolvedora" in res.json()["text"]
    assert "Marcos" in res.json()["text"]
