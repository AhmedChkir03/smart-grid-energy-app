from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.api.routes.zones import router as zones_router
from app.api.routes.devices import router as devices_router
from app.api.routes.simulation import router as simulation_router
from app.core.database import init_db


def create_app() -> FastAPI:
    app = FastAPI(title="Smart Grid Simulator API", version="1.0.0")

    # Local UI runs on a different port; allow localhost.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost", "http://127.0.0.1", "http://localhost:8501", "http://127.0.0.1:8501"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    def _startup() -> None:
        init_db()

    app.include_router(auth_router)
    app.include_router(zones_router)
    app.include_router(devices_router)
    app.include_router(simulation_router)

    return app


app = create_app()
