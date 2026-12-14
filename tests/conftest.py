"""Fixtures compartilhadas: um SDK falso na fronteira externa, sem rede e sem custo."""

from collections.abc import Iterator
from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any, cast

import pytest
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.testclient import TestClient
from google import genai
from google.genai import types
from pydantic import BaseModel

from lab.main import create_app
from lab.prompts import SUMMARY_SYSTEM_PROMPT
from lab.services.conversation import ConversationService
from lab.services.llm import LLM
from lab.settings import Settings

USER_HEADER = "X-User-Id"
DEFAULT_USER = "ana"

# Os testes de integração decidem se rodam olhando GOOGLE_API_KEY, que vive no .env.
load_dotenv()


@dataclass(frozen=True, slots=True)
class Call:
    """Uma chamada recebida pelo SDK falso."""

    model: str
    contents: Any
    config: types.GenerateContentConfig


class FakeModels:
    """Imita `client.models` do SDK do Gemini e guarda o que recebeu."""

    def __init__(self, text: str = "ola", parsed: BaseModel | None = None) -> None:
        """Define a resposta fixa; `error` faz as chamadas falharem."""
        self.text = text
        self.parsed = parsed
        self.summary_text = "resumo da conversa"
        self.error: Exception | None = None
        self.calls: list[Call] = []

    def generate_content(
        self, model: str, contents: Any, config: types.GenerateContentConfig
    ) -> SimpleNamespace:
        """Devolve uma resposta fixa com 4 tokens de entrada e 2 de saída."""
        if self.error:
            raise self.error
        self.calls.append(Call(model, contents, config))
        is_summary = config.system_instruction == SUMMARY_SYSTEM_PROMPT
        return SimpleNamespace(
            text=self.summary_text if is_summary else self.text,
            parsed=self.parsed,
            candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="STOP"))],
            usage_metadata=SimpleNamespace(
                prompt_token_count=4, candidates_token_count=2, thoughts_token_count=0
            ),
        )

    def generate_content_stream(
        self, model: str, contents: Any, config: types.GenerateContentConfig
    ) -> Iterator[SimpleNamespace]:
        """Emite pedaços (um deles vazio, que o serviço deve ignorar)."""
        if self.error:
            raise self.error
        self.calls.append(Call(model, contents, config))
        for piece in ["a", "", "b"]:
            yield SimpleNamespace(text=piece)


@pytest.fixture
def models() -> FakeModels:
    """SDK falso, para inspecionar chamadas ou injetar erros."""
    return FakeModels()


@pytest.fixture
def llm(models: FakeModels) -> LLM:
    """LLM real sobre o SDK falso."""
    return LLM(cast(genai.Client, SimpleNamespace(models=models)), "fake-model")


@pytest.fixture
def app(llm: LLM) -> FastAPI:
    """Aplicação com o LLM falso injetado."""
    return create_app(llm, Settings(database_url="sqlite://"))


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    """Cliente HTTP da aplicação."""
    return TestClient(app, headers={USER_HEADER: DEFAULT_USER})


@pytest.fixture
def conversation(app: FastAPI) -> ConversationService:
    """Serviço de conversa da mesma aplicação que o `client` usa."""
    return app.state.conversation


@pytest.fixture
def small_client(llm: LLM) -> TestClient:
    """Aplicação com janela de contexto minúscula, para provocar o resumo em poucos turnos."""
    settings = Settings(context_limit_tokens=10, keep_messages=2, database_url="sqlite://")
    return TestClient(create_app(llm, settings), headers={USER_HEADER: DEFAULT_USER})
