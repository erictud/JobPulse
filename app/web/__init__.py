# expose web dependencies and FastAPI routers
from app.web.dependencies import ServiceContainer, get_optional_user, get_services
from app.web.routes_admin import router as admin_router
from app.web.routes_applications import router as applications_router
from app.web.routes_auth import router as auth_router
from app.web.routes_jobs import router as jobs_router
from app.web.routes_reports import router as reports_router
