"""Testes do serviço de LLM (fase 1): configuração enviada, tokens e saída estruturada."""

import os

import pytest
from pydantic import BaseModel

from lab.services.llm import LLM, Answer, estimate_cost_usd
from lab.settings import Settings
from tests.conftest import FakeModels


class Order(BaseModel):
    name: str
    days: int


def test_ask_returns_text_tokens_and_config(llm: LLM, models: FakeModels) -> None:
    answer = llm.ask("oi", system="seja breve", temperature=0.1)
    assert answer.text == "ola"
    assert (answer.input_tokens, answer.output_tokens) == (4, 2)
    assert answer.total_tokens == 6
    config = models.calls[0]["config"]
    assert config.system_instruction == "seja breve"
    assert config.temperature == 0.1


def test_ask_exposes_stop_reason(llm: LLM) -> None:
    assert llm.ask("oi").stop_reason == "STOP"


def test_structured_uses_parsed_when_available(llm: LLM, models: FakeModels) -> None:
    expected = Order(name="Ana", days=10)
    models.parsed = expected
    assert llm.ask_structured("x", Order) == expected


def test_structured_falls_back_to_text_json(llm: LLM, models: FakeModels) -> None:
    models.text = '{"name": "Bia", "days": 5}'
    assert llm.ask_structured("x", Order) == Order(name="Bia", days=5)


def test_stream_skips_empty_chunks(llm: LLM) -> None:
    assert list(llm.ask_stream("x")) == ["a", "b"]


def test_cost_counts_reasoning_as_output() -> None:
    answer = Answer("t", "m", 1_000_000, 500_000, 500_000, 0.1)
    assert estimate_cost_usd(answer, 0.30, 2.50) == pytest.approx(0.30 + 2.50)


def test_missing_api_key_fails_early() -> None:
    with pytest.raises(RuntimeError, match="GOOGLE_API_KEY"):
        LLM.from_settings(Settings(google_api_key="", model="m"))


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("GOOGLE_API_KEY"), reason="sem GOOGLE_API_KEY")
def test_real_gemini_call() -> None:
    real = LLM.from_settings(Settings.from_env())
    answer = real.ask("Responda apenas: ok", temperature=0, reasoning_budget=0, max_tokens=20)
    assert answer.text.strip() != ""
    assert answer.input_tokens > 0
