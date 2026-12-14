"""ticket-rush: a concert-ticketing API for load-testing demos."""
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import settings
from app.faults import DropResponseAfterCommit
from app.errors import AppError, app_error_handler
from app.ratelimit import RateLimit
from app.routes import admin, events, health, orders, reservations
from app.seed import load_seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    await load_seed()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="ticket-rush", version="0.1.0", lifespan=lifespan)
    app.add_exception_handler(AppError, app_error_handler)

    if settings.drop_response_after_commit_pct > 0:
        app.add_middleware(DropResponseAfterCommit)
    app.add_middleware(RateLimit)          # limits only when RATE_LIMIT=on; always counts

    app.include_router(events.router)
    app.include_router(reservations.router)
    app.include_router(orders.router)
    app.include_router(health.router)
    if settings.admin_enabled:
        app.include_router(admin.router, include_in_schema=False)
    return app


app = create_app()
