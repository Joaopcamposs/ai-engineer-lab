"""Fábrica da aplicação FastAPI.

Rodar: `make run` e abrir http://localhost:8000 (chat) ou /docs (Swagger).
"""

from datetime import date
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from lab import __version__
from lab.db.database import Database
from lab.db.seed import seed_demo_data
from lab.errors import register_error_handlers
from lab.repositories.employees import EmployeeRepository
from lab.request_id import HEADER, register_request_id
from lab.routers import chat, employees, health, llm
from lab.services.conversation import ConversationService
from lab.services.llm import LLM
from lab.services.memory import SessionStore
from lab.settings import Settings

WEB_DIR = Path(__file__).resolve().parent / "web"


def create_app(llm_service: LLM | None = None, settings: Settings | None = None) -> FastAPI:
    """Monta a aplicação. Nos testes, injete um `LLM` falso; sem argumentos usa o Gemini real."""
    settings = settings or Settings.from_env()
    llm_service = llm_service or LLM.from_settings(settings)
    app = FastAPI(title="ai-engineer-lab", version=__version__)
    app.state.llm = llm_service
    app.state.conversation = ConversationService(
        llm_service,
        SessionStore(settings.max_sessions),
        limit_tokens=settings.context_limit_tokens,
        keep_messages=settings.keep_messages,
    )

    database = Database(settings.database_url)
    database.create_tables()
    if settings.seed_demo_data:
        with database.session() as session:
            if EmployeeRepository(session).is_empty():
                seed_demo_data(session, date.today())
    app.state.database = database

    register_error_handlers(app)
    register_request_id(app)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=list(settings.cors_origins),
            allow_methods=["GET", "POST", "DELETE"],
            allow_headers=["Content-Type", HEADER],
            expose_headers=[HEADER],
        )
    app.include_router(health.router)
    app.include_router(llm.router)
    app.include_router(employees.router)
    app.include_router(chat.router)

    # Por último: a raiz serve o front e não pode esconder as rotas da API.
    app.mount("/", StaticFiles(directory=WEB_DIR, html=True), name="web")
    return app
