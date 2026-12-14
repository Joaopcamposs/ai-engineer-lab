"""Fase 1: chamadas diretas ao Gemini, sem framework.

Três formas de usar um LLM, base de tudo que vem depois:
  1. texto livre       -> `LLM.ask`
  2. saída estruturada -> `LLM.ask_structured` (JSON validado por Pydantic)
  3. streaming         -> `LLM.ask_stream` (tokens chegando aos poucos)
"""

import time
from collections.abc import Iterator
from dataclasses import dataclass

from google import genai
from google.genai import types
from pydantic import BaseModel

from lab.settings import Settings


@dataclass(frozen=True, slots=True)
class Answer:
    """Resposta de uma chamada de texto, com o que ela custou."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    latency_s: float
    stop_reason: str = ""

    @property
    def total_tokens(self) -> int:
        """Soma de entrada, saída e raciocínio."""
        return self.input_tokens + self.output_tokens + self.reasoning_tokens


def estimate_cost_usd(
    answer: Answer, usd_per_million_input: float, usd_per_million_output: float
) -> float:
    """Estima o custo em dólares. Os preços mudam: informe os da tabela oficial vigente.

    Tokens de raciocínio são cobrados como saída.
    """
    output = answer.output_tokens + answer.reasoning_tokens
    return (
        answer.input_tokens * usd_per_million_input + output * usd_per_million_output
    ) / 1_000_000


class LLM:
    """Fachada sobre o SDK do Gemini: o resto do código nunca fala com o SDK direto."""

    def __init__(self, client: genai.Client, model: str) -> None:
        """Recebe o cliente do SDK já pronto (injeção), o que permite trocá-lo nos testes."""
        self._client = client
        self.model = model

    @classmethod
    def from_settings(cls, settings: Settings) -> LLM:
        """Cria o cliente real; falha cedo e com mensagem clara se a chave não existir."""
        if not settings.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY ausente. Copie .env.example para .env e preencha.")
        return cls(genai.Client(api_key=settings.google_api_key), settings.model)

    def ask(
        self,
        prompt: str | list[types.Content],
        *,
        system: str | None = None,
        temperature: float = 0.7,
        max_tokens: int | None = None,
        reasoning_budget: int | None = None,
    ) -> Answer:
        """Uma pergunta, uma resposta em texto.

        `prompt` é um texto ou o histórico da conversa como lista de `types.Content`.

        `temperature`: 0 é mais determinístico, ~1 é mais variado. `reasoning_budget`: tokens de
        "pensamento" (0 desliga, None usa o padrão do modelo).
        """
        started = time.perf_counter()
        response = self._client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=self._config(system, temperature, max_tokens, reasoning_budget),
        )
        return self._to_answer(response, started)

    def ask_structured[T: BaseModel](
        self,
        prompt: str,
        schema: type[T],
        *,
        system: str | None = None,
        temperature: float = 0.0,
    ) -> T:
        """Faz o modelo responder em JSON que obedece ao `schema`, já validado e tipado.

        Útil para extrair dados de texto livre.
        """
        response = self._client.models.generate_content(
            model=self.model,
            contents=prompt,
            config=self._config(system, temperature, None, None, response_schema=schema),
        )
        if isinstance(response.parsed, schema):
            return response.parsed
        return schema.model_validate_json(response.text or "")

    def ask_stream(
        self,
        prompt: str | list[types.Content],
        *,
        system: str | None = None,
        temperature: float = 0.7,
    ) -> Iterator[str]:
        """Devolve a resposta em pedaços de texto, conforme o modelo gera."""
        for chunk in self._client.models.generate_content_stream(
            model=self.model,
            contents=prompt,
            config=self._config(system, temperature, None, None),
        ):
            if chunk.text:
                yield chunk.text

    @staticmethod
    def _config(
        system: str | None,
        temperature: float,
        max_tokens: int | None,
        reasoning_budget: int | None,
        response_schema: type[BaseModel] | None = None,
    ) -> types.GenerateContentConfig:
        """Monta a configuração da chamada; com `response_schema` a saída vira JSON validado."""
        thinking = (
            types.ThinkingConfig(thinking_budget=reasoning_budget)
            if reasoning_budget is not None
            else None
        )
        return types.GenerateContentConfig(
            system_instruction=system,
            temperature=temperature,
            max_output_tokens=max_tokens,
            thinking_config=thinking,
            response_mime_type="application/json" if response_schema else None,
            response_schema=response_schema,
        )

    def _to_answer(self, response: types.GenerateContentResponse, started: float) -> Answer:
        """Converte a resposta do SDK; o `stop_reason` evita o silêncio de um texto vazio."""
        usage = response.usage_metadata
        candidates = response.candidates or []
        reason = candidates[0].finish_reason if candidates else None
        return Answer(
            text=response.text or "",
            model=self.model,
            input_tokens=(usage.prompt_token_count or 0) if usage else 0,
            output_tokens=(usage.candidates_token_count or 0) if usage else 0,
            reasoning_tokens=(usage.thoughts_token_count or 0) if usage else 0,
            latency_s=time.perf_counter() - started,
            stop_reason=reason.name if reason else "",
        )
