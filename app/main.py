from contextlib import asynccontextmanager
import os

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.web import (
    admin_router,
    applications_router,
    auth_router,
    init_services,
    jobs_router,
    reports_router,
)


def create_app(db_path=None, export_dir=None, seed_admin=True) -> FastAPI:
    """Create and configure the JobPulse FastAPI application."""
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        application.state.services = init_services(
            db_path=db_path,
            export_dir=export_dir,
            seed_admin=seed_admin,
        )
        yield

    application = FastAPI(
        title="JobPulse",
        description="IT job scraper, market statistics, search, and application tracker",
        version="1.0.0",
        lifespan=lifespan,
    )

    application.state.db_path = db_path
    application.state.export_dir = export_dir
    application.state.seed_admin = seed_admin
    application.state.services = (
        init_services(db_path=db_path, export_dir=export_dir, seed_admin=seed_admin)
        if db_path is not None
        else None
    )

    static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
    os.makedirs(static_dir, exist_ok=True)
    application.mount("/static", StaticFiles(directory=static_dir), name="static")

    application.include_router(auth_router)
    application.include_router(jobs_router)
    application.include_router(applications_router)
    application.include_router(admin_router)
    application.include_router(reports_router)

    return application


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
