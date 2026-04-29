from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from quant_mvp.routes import create_api_router
from quant_mvp.services.container import create_services
from quant_mvp.settings import Settings, get_settings


def create_app(settings: Settings | None = None) -> FastAPI:
    active_settings = settings or get_settings()
    services = create_services(active_settings)
    app = FastAPI(
        title="Crypto Quant MVP",
        version="0.1.0",
        description="LLM-assisted crypto quant research orchestrator.",
    )
    app.state.settings = active_settings
    app.state.services = services
    app.include_router(create_api_router(services))

    static_dir = Path(__file__).parent / "static"
    app.mount("/", StaticFiles(directory=static_dir, html=True), name="static")
    return app


app = create_app()

