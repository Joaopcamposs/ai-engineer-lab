"""Contratos da API (entrada e saída)."""

from pydantic import BaseModel, Field


class PerguntaIn(BaseModel):
    pergunta: str = Field(min_length=1, max_length=4000)
    system: str | None = Field(default=None, max_length=2000)
    temperatura: float = Field(default=0.7, ge=0, le=2)
    max_tokens: int | None = Field(default=None, ge=1, le=8192)


class RespostaOut(BaseModel):
    texto: str
    modelo: str
    tokens_entrada: int
    tokens_saida: int
    tokens_raciocinio: int
    tokens_total: int
    latencia_s: float


class ExtracaoIn(BaseModel):
    texto: str = Field(min_length=1, max_length=4000)


class PedidoFerias(BaseModel):
    nome: str
    dias: int = Field(description="Quantidade de dias de férias solicitados")
    inicio: str = Field(description="Data de início no formato AAAA-MM-DD")
