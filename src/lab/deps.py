"""Dependências do FastAPI: tudo que os routers recebem pronto, em vez de criar."""

from typing import Annotated

from fastapi import Depends, Request

from lab.services.conversation import ConversationService
from lab.services.llm import LLM


def get_llm(request: Request) -> LLM:
    """Entrega o LLM guardado no estado da aplicação (criado em `create_app`)."""
    return request.app.state.llm


LLMDep = Annotated[LLM, Depends(get_llm)]


def get_conversation(request: Request) -> ConversationService:
    """Entrega o serviço de conversa guardado no estado da aplicação."""
    return request.app.state.conversation


ConversationDep = Annotated[ConversationService, Depends(get_conversation)]
