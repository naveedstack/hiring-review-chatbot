"""FastAPI application. Run from backend/:  uvicorn app.main:app --reload"""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Callable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.config import Settings, get_settings
from app.core import llm
from app.db.engine import Engine, init_db, make_engine
from app.services.qa_service import QAService
from app.services.runner import BatchRunner


def _default_client_factory(settings: Settings) -> Callable[[], llm.LLMClient]:
    return lambda: llm.make_client(settings.llm_provider, settings.llm_model,
                                   settings.gemini_api_key, settings.openai_api_key)


def create_app(settings: Settings | None = None, engine: Engine | None = None,
               client_factory: Callable[[], llm.LLMClient] | None = None) -> FastAPI:
    settings = settings or get_settings()
    engine = engine or make_engine(settings.database_url)
    runner = BatchRunner(engine, client_factory or _default_client_factory(settings),
                         settings.prompt_version, file_workers=settings.max_concurrency)
    qa_service = QAService(engine, runner)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db(engine)
        runner.recover()
        yield
        runner.shutdown()
        qa_service.shutdown()

    app = FastAPI(title="Resume review – Excel & Cost Accountant", version="1.0", lifespan=lifespan)
    app.state.settings = settings
    app.state.runner = runner
    app.state.qa = qa_service
    app.add_middleware(CORSMiddleware, allow_origins=list(settings.cors_origins), allow_credentials=False,
                       allow_methods=["GET", "POST"], allow_headers=["*"],
                       expose_headers=["Content-Disposition"])  # the export's file name
    app.include_router(router)
    return app


def __getattr__(name: str):
    # `uvicorn app.main:app` builds the real app lazily, so importing this module (tests) has no side effects.
    if name == "app":
        global app
        app = create_app()
        return app
    raise AttributeError(name)
