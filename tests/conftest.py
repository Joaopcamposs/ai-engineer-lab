"""Fixtures compartilhadas: um SDK falso na fronteira externa, sem rede e sem custo."""

from types import SimpleNamespace
from typing import Any, cast

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient
from google import genai
from pydantic import BaseModel

from lab.main import create_app
from lab.services.llm import LLM

# Os testes de integração decidem se rodam olhando GOOGLE_API_KEY, que vive no .env.
load_dotenv()


class FakeModels:
    """Imita `client.models` do SDK do Gemini e guarda o que recebeu."""

    def __init__(self, text: str = "ola", parsed: BaseModel | None = None) -> None:
        """Define a resposta fixa; `error` faz as chamadas falharem."""
        self.text = text
        self.parsed = parsed
        self.error: Exception | None = None
        self.calls: list[dict[str, Any]] = []

    def generate_content(self, **kwargs: Any) -> SimpleNamespace:
        """Devolve uma resposta fixa com 4 tokens de entrada e 2 de saída."""
        if self.error:
            raise self.error
        self.calls.append(kwargs)
        return SimpleNamespace(
            text=self.text,
            parsed=self.parsed,
            candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="STOP"))],
            usage_metadata=SimpleNamespace(
                prompt_token_count=4, candidates_token_count=2, thoughts_token_count=0
            ),
        )

    def generate_content_stream(self, **kwargs: Any):
        """Emite pedaços (um deles vazio, que o serviço deve ignorar)."""
        if self.error:
            raise self.error
        self.calls.append(kwargs)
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
def client(llm: LLM) -> TestClient:
    """Cliente HTTP da aplicação, com o LLM falso injetado."""
    return TestClient(create_app(llm))
