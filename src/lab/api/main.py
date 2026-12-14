"""API da fase 1: expõe os três modos de chamada ao LLM.

Rodar: make run  ->  http://localhost:8000/docs
"""

import json
from collections.abc import Iterator
from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from google import genai
from google.genai import errors as genai_errors

from lab.api.schemas import ExtracaoIn, PedidoFerias, PerguntaIn, RespostaOut
from lab.config import MODELO_PADRAO
from lab.llm import criar_cliente, perguntar, perguntar_estruturado, perguntar_stream

WEB_DIR = Path(__file__).resolve().parent.parent / "web"
SYSTEM_PADRAO = "Você é a Lana, assistente de RH. Responda em português, de forma objetiva."


@lru_cache
def obter_cliente() -> genai.Client:
    return criar_cliente()


ClienteDep = Annotated[genai.Client, Depends(obter_cliente)]


def create_app() -> FastAPI:
    app = FastAPI(title="ai-engineer-lab", version="0.1.0")

    @app.exception_handler(genai_errors.APIError)
    async def erro_do_provedor(_: Request, exc: genai_errors.APIError):
        # O erro é do provedor do LLM, não do cliente: 502 e sem vazar detalhes internos.
        return JSONResponse(status_code=502, content={"erro": "Falha no provedor do LLM."})

    @app.get("/health")
    def health():
        return {"status": "ok", "modelo": MODELO_PADRAO}

    @app.post("/v1/perguntar", response_model=RespostaOut)
    def post_perguntar(req: PerguntaIn, cliente: ClienteDep):
        r = perguntar(
            req.pergunta,
            system=req.system or SYSTEM_PADRAO,
            temperatura=req.temperatura,
            max_tokens=req.max_tokens,
            cliente=cliente,
        )
        return RespostaOut(**r.__dict__, tokens_total=r.tokens_total)

    @app.post("/v1/extrair-ferias", response_model=PedidoFerias)
    def post_extrair_ferias(req: ExtracaoIn, cliente: ClienteDep):
        return perguntar_estruturado(req.texto, PedidoFerias, cliente=cliente)

    @app.post("/v1/perguntar/stream")
    def post_perguntar_stream(req: PerguntaIn, cliente: ClienteDep):
        def eventos() -> Iterator[str]:
            try:
                for pedaco in perguntar_stream(
                    req.pergunta,
                    system=req.system or SYSTEM_PADRAO,
                    temperatura=req.temperatura,
                    cliente=cliente,
                ):
                    yield f"data: {json.dumps({'texto': pedaco}, ensure_ascii=False)}\n\n"
                yield "event: fim\ndata: {}\n\n"
            except genai_errors.APIError:
                yield 'event: erro\ndata: {"erro": "Falha no provedor do LLM."}\n\n'

        return StreamingResponse(eventos(), media_type="text/event-stream")

    # Por último: a raiz serve o front e não pode esconder as rotas da API.
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")

    return app


app = create_app()
