"""Dependências do FastAPI: tudo que os routers recebem pronto, em vez de criar."""

from typing import Annotated

from fastapi import Depends, Request

from lab.services.llm import LLM


def get_llm(request: Request) -> LLM:
    """Entrega o LLM guardado no estado da aplicação (criado em `create_app`)."""
    return request.app.state.llm


LLMDep = Annotated[LLM, Depends(get_llm)]
