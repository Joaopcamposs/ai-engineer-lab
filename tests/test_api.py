"""Testes da API com cliente falso (sem rede)."""

from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from google.genai import errors as genai_errors

from lab.api.main import app, obter_cliente
from lab.api.schemas import PedidoFerias


class ModelosFalsos:
    def __init__(self):
        self.erro = None
        self.ultimo = None

    def _checar(self):
        if self.erro:
            raise self.erro

    def generate_content(self, **kw):
        self._checar()
        self.ultimo = kw
        parsed = PedidoFerias(nome="Ana", dias=10, inicio="2027-03-15")
        return SimpleNamespace(
            text="ola",
            parsed=parsed,
            candidates=[SimpleNamespace(finish_reason=SimpleNamespace(name="STOP"))],
            usage_metadata=SimpleNamespace(
                prompt_token_count=4, candidates_token_count=2, thoughts_token_count=0
            ),
        )

    def generate_content_stream(self, **kw):
        self._checar()
        for p in ["a", "b"]:
            yield SimpleNamespace(text=p)


@pytest.fixture
def api():
    modelos = ModelosFalsos()
    app.dependency_overrides[obter_cliente] = lambda: SimpleNamespace(models=modelos)
    yield TestClient(app), modelos
    app.dependency_overrides.clear()


def test_health(api):
    cliente, _ = api
    assert cliente.get("/health").json()["status"] == "ok"


def test_perguntar(api):
    cliente, modelos = api
    r = cliente.post("/v1/perguntar", json={"pergunta": "oi", "temperatura": 0.1})
    assert r.status_code == 200
    corpo = r.json()
    assert corpo["texto"] == "ola"
    assert corpo["tokens_total"] == 6
    assert corpo["motivo_parada"] == "STOP"
    assert modelos.ultimo["config"].system_instruction  # system padrão aplicado


def test_perguntar_valida_entrada(api):
    cliente, _ = api
    assert cliente.post("/v1/perguntar", json={"pergunta": ""}).status_code == 422
    assert (
        cliente.post("/v1/perguntar", json={"pergunta": "x", "temperatura": 5}).status_code == 422
    )


def test_extrair_ferias(api):
    cliente, _ = api
    r = cliente.post("/v1/extrair-ferias", json={"texto": "Ana quer 10 dias em 15/03/2027"})
    assert r.json() == {"nome": "Ana", "dias": 10, "inicio": "2027-03-15"}


def test_stream_sse(api):
    cliente, _ = api
    r = cliente.post("/v1/perguntar/stream", json={"pergunta": "oi"})
    assert r.headers["content-type"].startswith("text/event-stream")
    assert 'data: {"texto": "a"}' in r.text
    assert "event: fim" in r.text


def test_erro_do_provedor_vira_502_sem_vazar_detalhe(api):
    cliente, modelos = api
    modelos.erro = genai_errors.APIError(500, {"error": {"message": "segredo interno"}})
    r = cliente.post("/v1/perguntar", json={"pergunta": "oi"})
    assert r.status_code == 502
    assert "segredo" not in r.text


def test_front_servido_na_raiz(api):
    cliente, _ = api
    r = cliente.get("/")
    assert r.status_code == 200
    assert "text/html" in r.headers["content-type"]
    assert "Lana" in r.text


@pytest.mark.parametrize(
    "caminho",
    [
        "/style.css",
        "/app.js",
        "/manifest.webmanifest",
        "/brand/logo.svg",
        "/brand/icon-192.png",
        "/brand/apple-touch-icon.png",
        "/brand/favicon-32.png",
    ],
)
def test_arquivos_estaticos_existem(api, caminho):
    cliente, _ = api
    assert cliente.get(caminho).status_code == 200


def test_front_nao_esconde_a_api(api):
    cliente, _ = api
    assert cliente.get("/health").json()["status"] == "ok"
    assert cliente.get("/docs").status_code == 200
    assert cliente.get("/nao-existe").status_code == 404
