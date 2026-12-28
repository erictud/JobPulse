import os
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

from app.auth.admin_service import AdminService
from app.auth.auth_service import AuthService
from app.auth.security import SESSION_COOKIE_NAME
from app.database.connection import resolve_db_path
from app.documents.report_service import ReportService
from app.services.aggregation_service import AggregationService
from app.services.application_lifecycle import ApplicationLifecycleService
from app.services.search_service import SearchService
from app.services.statistics_service import StatisticsService
from app.services.tracker_service import TrackerService

TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


class ServiceContainer:
    """Holds all backend service instances bound to the active database path."""

    def __init__(self, db_path=None, export_dir=None):
        self.db_path = resolve_db_path(db_path)
        self.export_dir = export_dir or os.environ.get("EXPORT_DIR", "exports")
        self.auth = AuthService(db_path=self.db_path)
        self.admin = AdminService(db_path=self.db_path)
        self.aggregator = AggregationService(db_path=self.db_path)
        self.search = SearchService(db_path=self.db_path)
        self.tracker = TrackerService(db_path=self.db_path)
        self.lifecycle = ApplicationLifecycleService(db_path=self.db_path)
        self.stats = StatisticsService()
        self.reports = ReportService(db_path=self.db_path, export_dir=self.export_dir)


def init_services(db_path=None, export_dir=None, seed_admin=True) -> ServiceContainer:
    """Create a ServiceContainer and seed default sources and admin account."""
    container = ServiceContainer(db_path=db_path, export_dir=export_dir)
    container.admin.sources.seed_default_sources()
    if seed_admin:
        container.auth.ensure_default_admin()
    return container


def get_services(request: Request) -> ServiceContainer:
    container = getattr(request.app.state, "services", None)
    if container is None:
        container = init_services(
            db_path=getattr(request.app.state, "db_path", None),
            export_dir=getattr(request.app.state, "export_dir", None),
            seed_admin=getattr(request.app.state, "seed_admin", True),
        )
        request.app.state.services = container
    return container


def get_optional_user(request: Request):
    services = get_services(request)
    cookie_val = request.cookies.get(SESSION_COOKIE_NAME)
    if not cookie_val:
        return None
    return services.auth.get_user_from_cookie(cookie_val)


def _safe_local_path(path: str, fallback: str = "/") -> str:
    """Keep redirect targets local to this application."""
    if not path or not path.startswith("/") or path.startswith("//"):
        return fallback
    return path


def redirect_with_message(path: str, msg: str = "", err: str = "", extra_params: dict = None):
    """Redirect with status 303 while replacing any previous msg/err query params."""
    safe_path = _safe_local_path(path)
    parts = urlsplit(safe_path)
    query_items = [(k, v) for k, v in parse_qsl(parts.query) if k not in ("msg", "err")]

    if extra_params:
        for k, v in extra_params.items():
            if v is not None and str(v) != "":
                query_items.append((k, str(v)))
    if msg:
        query_items.append(("msg", msg))
    if err:
        query_items.append(("err", err))

    target = urlunsplit(("", "", parts.path, urlencode(query_items), ""))
    return RedirectResponse(url=target, status_code=303)


def render_page(request: Request, template_name: str, context: dict = None, status_code: int = 200):
    base_context = {
        "request": request,
        "current_user": get_optional_user(request),
        "flash_msg": request.query_params.get("msg", ""),
        "flash_err": request.query_params.get("err", ""),
    }
    if context:
        base_context.update(context)
    return templates.TemplateResponse(
        request=request,
        name=template_name,
        context=base_context,
        status_code=status_code,
    )
