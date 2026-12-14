"""Fábrica da aplicação FastAPI.

Rodar: `make run` e abrir http://localhost:8000 (chat) ou /docs (Swagger).
"""

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from lab import __version__
from lab.errors import register_error_handlers
from lab.routers import health, llm
from lab.services.llm import LLM
from lab.settings import Settings

WEB_DIR = Path(__file__).resolve().parent / "web"


def create_app(llm_service: LLM | None = None) -> FastAPI:
    """Monta a aplicação. Nos testes, injete um `LLM` falso; sem argumento usa o Gemini real."""
    app = FastAPI(title="ai-engineer-lab", version=__version__)
    app.state.llm = llm_service or LLM.from_settings(Settings.from_env())

    register_error_handlers(app)
    app.include_router(health.router)
    app.include_router(llm.router)

    # Por último: a raiz serve o front e não pode esconder as rotas da API.
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app
