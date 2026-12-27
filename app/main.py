# import asynccontextmanager and os for FastAPI startup lifespan and static paths
from contextlib import asynccontextmanager
import os

# import FastAPI and StaticFiles mount
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

# import ServiceContainer and modular web routers
from app.web import (
    ServiceContainer,
    admin_router,
    applications_router,
    auth_router,
    jobs_router,
    reports_router,
)


# factory function creating a configured JobPulse FastAPI application
def create_app(db_path=None, export_dir=None, seed_admin=True) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI):
        container = ServiceContainer(db_path=db_path, export_dir=export_dir)
        container.admin.sources.seed_default_sources()
        if seed_admin:
            container.auth.ensure_default_admin()
        application.state.services = container
        yield

    application = FastAPI(
        title="JobPulse",
        description="IT Job Scraper, Market Statistics, Search & Application Tracker",
        version="1.0.0",
        lifespan=lifespan,
    )

    # store configuration on app.state so services initialize cleanly in lifespan or on first request
    application.state.db_path = db_path
    application.state.export_dir = export_dir
    application.state.seed_admin = seed_admin
    application.state.services = None
    if db_path is not None:
        container = ServiceContainer(db_path=db_path, export_dir=export_dir)
        container.admin.sources.seed_default_sources()
        if seed_admin:
            container.auth.ensure_default_admin()
        application.state.services = container

    # mount static CSS assets folder
    static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
    os.makedirs(static_dir, exist_ok=True)
    application.mount("/static", StaticFiles(directory=static_dir), name="static")

    # register all modular route groups
    application.include_router(auth_router)
    application.include_router(jobs_router)
    application.include_router(applications_router)
    application.include_router(admin_router)
    application.include_router(reports_router)

    return application


# default ASGI application instance used by `uvicorn app.main:app --reload`
app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
