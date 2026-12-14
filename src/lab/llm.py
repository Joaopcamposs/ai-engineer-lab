"""Fase 1: chamadas diretas ao Gemini (sem framework).

Três formas de usar um LLM, as bases de tudo que vem depois:
  1. texto livre      -> perguntar()
  2. saída estruturada -> perguntar_estruturado()  (JSON validado por Pydantic)
  3. streaming         -> perguntar_stream()       (tokens chegando aos poucos)
"""

import time
from collections.abc import Iterator
from dataclasses import dataclass

from google import genai
from google.genai import types
from pydantic import BaseModel

from lab.config import MODELO_PADRAO, obter_api_key


@dataclass(frozen=True)
class Resposta:
    texto: str
    modelo: str
    tokens_entrada: int
    tokens_saida: int
    tokens_raciocinio: int
    latencia_s: float
    motivo_parada: str = ""

    @property
    def tokens_total(self) -> int:
        return self.tokens_entrada + self.tokens_saida + self.tokens_raciocinio


def criar_cliente() -> genai.Client:
    return genai.Client(api_key=obter_api_key())


def _config(
    system: str | None,
    temperatura: float,
    max_tokens: int | None,
    raciocinio: int | None,
    **extra,
) -> types.GenerateContentConfig:
    thinking = types.ThinkingConfig(thinking_budget=raciocinio) if raciocinio is not None else None
    return types.GenerateContentConfig(
        system_instruction=system,
        temperature=temperatura,
        max_output_tokens=max_tokens,
        thinking_config=thinking,
        **extra,
    )


def _resposta(resp, modelo: str, inicio: float) -> Resposta:
    uso = resp.usage_metadata
    candidatos = resp.candidates or []
    motivo = candidatos[0].finish_reason if candidatos else None
    return Resposta(
        texto=resp.text or "",
        modelo=modelo,
        tokens_entrada=(uso.prompt_token_count or 0) if uso else 0,
        tokens_saida=(uso.candidates_token_count or 0) if uso else 0,
        tokens_raciocinio=(uso.thoughts_token_count or 0) if uso else 0,
        latencia_s=time.perf_counter() - inicio,
        motivo_parada=getattr(motivo, "name", str(motivo or "")),
    )


def perguntar(
    prompt: str,
    *,
    system: str | None = None,
    temperatura: float = 0.7,
    max_tokens: int | None = None,
    raciocinio: int | None = None,
    modelo: str = MODELO_PADRAO,
    cliente: genai.Client | None = None,
) -> Resposta:
    """Uma pergunta, uma resposta em texto.

    temperatura: 0 = mais determinístico, ~1 = mais variado.
    raciocinio: orçamento de tokens de "pensamento" (0 desliga, None usa o padrão do modelo).
    """
    cliente = cliente or criar_cliente()
    inicio = time.perf_counter()
    resp = cliente.models.generate_content(
        model=modelo,
        contents=prompt,
        config=_config(system, temperatura, max_tokens, raciocinio),
    )
    return _resposta(resp, modelo, inicio)


def perguntar_estruturado[T: BaseModel](
    prompt: str,
    schema: type[T],
    *,
    system: str | None = None,
    temperatura: float = 0.0,
    modelo: str = MODELO_PADRAO,
    cliente: genai.Client | None = None,
) -> T:
    """Faz o modelo responder em JSON que obedece ao `schema` (Pydantic).

    Útil para extrair dados de texto livre. O retorno já vem validado e tipado.
    """
    cliente = cliente or criar_cliente()
    resp = cliente.models.generate_content(
        model=modelo,
        contents=prompt,
        config=_config(
            system,
            temperatura,
            None,
            None,
            response_mime_type="application/json",
            response_schema=schema,
        ),
    )
    if isinstance(resp.parsed, schema):
        return resp.parsed
    return schema.model_validate_json(resp.text or "")


def perguntar_stream(
    prompt: str,
    *,
    system: str | None = None,
    temperatura: float = 0.7,
    modelo: str = MODELO_PADRAO,
    cliente: genai.Client | None = None,
) -> Iterator[str]:
    """Devolve a resposta em pedaços, conforme o modelo gera."""
    cliente = cliente or criar_cliente()
    for pedaco in cliente.models.generate_content_stream(
        model=modelo,
        contents=prompt,
        config=_config(system, temperatura, None, None),
    ):
        if pedaco.text:
            yield pedaco.text


def estimar_custo_usd(
    resposta: Resposta, usd_por_milhao_entrada: float, usd_por_milhao_saida: float
) -> float:
    """Custo estimado. Os preços mudam: informe os valores da tabela oficial vigente.

    Tokens de raciocínio são cobrados como saída.
    """
    saida = resposta.tokens_saida + resposta.tokens_raciocinio
    return (
        resposta.tokens_entrada * usd_por_milhao_entrada + saida * usd_por_milhao_saida
    ) / 1_000_000
