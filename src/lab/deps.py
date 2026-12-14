"""Dependências do FastAPI: tudo que os routers recebem pronto, em vez de criar."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session as DbSession

from lab.domain.people import Employee
from lab.repositories.employees import EmployeeRepository
from lab.services.conversation import ConversationService
from lab.services.hr import HrService
from lab.services.llm import LLM

# Login simulado: o cliente diz quem é. A fase 7 troca isto por JWT sem mexer na autorização.
user_header = APIKeyHeader(
    name="X-User-Id",
    auto_error=False,
    description="Id do usuário (demo; veja GET /v1/demo-users). Será substituído por JWT.",
)


def get_llm(request: Request) -> LLM:
    """Entrega o LLM guardado no estado da aplicação (criado em `create_app`)."""
    return request.app.state.llm


LLMDep = Annotated[LLM, Depends(get_llm)]


def get_conversation(request: Request) -> ConversationService:
    """Entrega o serviço de conversa guardado no estado da aplicação."""
    return request.app.state.conversation


ConversationDep = Annotated[ConversationService, Depends(get_conversation)]


def get_db(request: Request) -> Iterator[DbSession]:
    """Abre uma sessão do banco por requisição e a fecha ao final."""
    with request.app.state.database.session() as session:
        yield session


DbDep = Annotated[DbSession, Depends(get_db)]


def get_hr(db: DbDep) -> HrService:
    """Monta o serviço de RH sobre a sessão da requisição."""
    return HrService(EmployeeRepository(db))


HrDep = Annotated[HrService, Depends(get_hr)]


def get_current_user(hr: HrDep, user_id: Annotated[str | None, Depends(user_header)]) -> Employee:
    """Quem está chamando; 401 se o cabeçalho faltar ou o usuário não existir."""
    return hr.authenticate(user_id)


CurrentUserDep = Annotated[Employee, Depends(get_current_user)]
