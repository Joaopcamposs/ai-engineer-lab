"""Contratos da API (entrada e saída)."""

from pydantic import BaseModel, ConfigDict, Field


class AskRequest(BaseModel):
    """Pergunta única ao modelo, sem memória (a memória chega na fase 2)."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"question": "O que é banco de horas?", "temperature": 0.2}]
        }
    )

    question: str = Field(min_length=1, max_length=4000)
    system: str | None = Field(default=None, max_length=2000)
    temperature: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int | None = Field(
        default=None,
        ge=1,
        le=8192,
        description="Limite da resposta. Muito baixo corta o texto (stop_reason=MAX_TOKENS).",
    )


class AskResponse(BaseModel):
    """Resposta do modelo com o consumo e a latência da chamada."""

    text: str
    model: str
    input_tokens: int
    output_tokens: int
    reasoning_tokens: int
    total_tokens: int
    latency_s: float
    stop_reason: str = Field(
        description="STOP = terminou normalmente; MAX_TOKENS = cortada pelo max_tokens"
    )


class ExtractionRequest(BaseModel):
    """Texto livre do qual se quer extrair um pedido de férias."""

    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"text": "Oi, sou a Ana Souza e quero 10 dias de férias a partir de 15/03/2027"}
            ]
        }
    )

    text: str = Field(min_length=1, max_length=4000)


class VacationRequest(BaseModel):
    """Pedido de férias extraído de texto livre (saída estruturada)."""

    name: str
    days: int = Field(description="Quantidade de dias de férias solicitados")
    start_date: str = Field(description="Data de início no formato AAAA-MM-DD")


class HealthResponse(BaseModel):
    """Estado do serviço."""

    status: str
    model: str


class ErrorResponse(BaseModel):
    """Corpo padrão de erro, sem detalhes internos."""

    error: str
