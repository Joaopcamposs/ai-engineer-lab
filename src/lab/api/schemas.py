"""Contratos da API (entrada e saída)."""

from pydantic import BaseModel, ConfigDict, Field


class PerguntaIn(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [{"pergunta": "O que é banco de horas?", "temperatura": 0.2}]
        }
    )

    pergunta: str = Field(min_length=1, max_length=4000)
    system: str | None = Field(default=None, max_length=2000)
    temperatura: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int | None = Field(
        default=None,
        ge=1,
        le=8192,
        description="Limite da resposta. Muito baixo corta o texto (motivo_parada=MAX_TOKENS).",
    )


class RespostaOut(BaseModel):
    texto: str
    modelo: str
    tokens_entrada: int
    tokens_saida: int
    tokens_raciocinio: int
    tokens_total: int
    latencia_s: float
    motivo_parada: str = Field(
        description="STOP = terminou normalmente; MAX_TOKENS = cortada pelo max_tokens"
    )


class ExtracaoIn(BaseModel):
    model_config = ConfigDict(
        json_schema_extra={
            "examples": [
                {"texto": "Oi, sou a Ana Souza e quero 10 dias de férias a partir de 15/03/2027"}
            ]
        }
    )

    texto: str = Field(min_length=1, max_length=4000)


class PedidoFerias(BaseModel):
    nome: str
    dias: int = Field(description="Quantidade de dias de férias solicitados")
    inicio: str = Field(description="Data de início no formato AAAA-MM-DD")
