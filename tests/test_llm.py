"""Testes da fase 1. Os unitários usam um cliente falso (sem rede, sem custo)."""

import os
from types import SimpleNamespace

import pytest
from pydantic import BaseModel

from lab.llm import Resposta, estimar_custo_usd, perguntar, perguntar_estruturado, perguntar_stream


class Pedido(BaseModel):
    nome: str
    dias: int


def _uso(entrada=10, saida=5, raciocinio=3):
    return SimpleNamespace(
        prompt_token_count=entrada,
        candidates_token_count=saida,
        thoughts_token_count=raciocinio,
    )


class ModelosFalsos:
    def __init__(self, texto="ola", parsed=None):
        self.texto, self.parsed, self.chamadas = texto, parsed, []

    def generate_content(self, **kw):
        self.chamadas.append(kw)
        return SimpleNamespace(
            text=self.texto,
            parsed=self.parsed,
            usage_metadata=_uso(),
            candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="STOP"))],
        )

    def generate_content_stream(self, **kw):
        self.chamadas.append(kw)
        for p in ["a", "", "b", "c"]:
            yield SimpleNamespace(text=p)


def _cliente(**kw):
    return SimpleNamespace(models=ModelosFalsos(**kw))


def test_perguntar_devolve_texto_e_tokens():
    c = _cliente()
    r = perguntar("oi", system="seja breve", temperatura=0.1, cliente=c)
    assert r.texto == "ola"
    assert (r.tokens_entrada, r.tokens_saida, r.tokens_raciocinio) == (10, 5, 3)
    assert r.tokens_total == 18
    cfg = c.models.chamadas[0]["config"]
    assert cfg.system_instruction == "seja breve"
    assert cfg.temperature == 0.1


def test_motivo_de_parada_e_exposto():
    r = perguntar("oi", cliente=_cliente())
    assert r.motivo_parada == "STOP"


def test_estruturado_usa_parsed_quando_existe():
    esperado = Pedido(nome="Ana", dias=10)
    r = perguntar_estruturado("x", Pedido, cliente=_cliente(parsed=esperado))
    assert r == esperado


def test_estruturado_cai_para_json_do_texto():
    r = perguntar_estruturado(
        "x", Pedido, cliente=_cliente(texto='{"nome": "Bia", "dias": 5}', parsed=None)
    )
    assert r == Pedido(nome="Bia", dias=5)


def test_stream_ignora_pedacos_vazios():
    assert list(perguntar_stream("x", cliente=_cliente())) == ["a", "b", "c"]


def test_custo_conta_raciocinio_como_saida():
    r = Resposta("t", "m", 1_000_000, 500_000, 500_000, 0.1)
    assert estimar_custo_usd(r, 0.30, 2.50) == pytest.approx(0.30 + 2.50)


@pytest.mark.integration
@pytest.mark.skipif(not os.getenv("GOOGLE_API_KEY"), reason="sem GOOGLE_API_KEY")
def test_chamada_real_ao_gemini():
    r = perguntar("Responda apenas: ok", temperatura=0, raciocinio=0, max_tokens=20)
    assert r.texto.strip() != ""
    assert r.tokens_entrada > 0
