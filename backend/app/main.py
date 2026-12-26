from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import models as _models  # noqa: F401
from app.api.routers.auth import router as auth_router
from app.api.routers.claims import router as claims_router
from app.api.routers.health import router as health_router
from app.api.routers.receipts import router as receipts_router
from app.api.routers.reports import router as reports_router
from app.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()

    application = FastAPI(
        title="Smart Expense Auditor",
        version="0.1.0",
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(claims_router)
    application.include_router(receipts_router)
    application.include_router(reports_router)

    return application


app = create_app()
