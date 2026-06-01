from __future__ import annotations

from fastapi import FastAPI

from app.api.dependencies import get_repository
from app.api.routes import router


def create_app() -> FastAPI:
    application = FastAPI(title="Bill Analysis Agent", version="0.1.0")
    application.include_router(router)
    return application


app = create_app()
