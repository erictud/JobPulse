# import os and urllib.parse.urlencode for template paths and redirect flash messages
import os
from urllib.parse import urlencode

# import FastAPI request and redirect utilities
from fastapi import Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates

# import authentication and admin services
from app.auth.admin_service import AdminService
from app.auth.auth_service import AuthService
from app.auth.security import SESSION_COOKIE_NAME
# import database path resolver
from app.database.connection import resolve_db_path
# import report generator service
from app.documents.report_service import ReportService
# import Section 3.1 and Section 3.2 business logic services
from app.services.aggregation_service import AggregationService
from app.services.application_lifecycle import ApplicationLifecycleService
from app.services.search_service import SearchService
from app.services.statistics_service import StatisticsService
from app.services.tracker_service import TrackerService


# locate the app/templates folder relative to this module
TEMPLATES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "templates")
templates = Jinja2Templates(directory=TEMPLATES_DIR)


# container holding initialized service objects bound to the active SQLite database path
class ServiceContainer:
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


# obtain the ServiceContainer attached to app.state (or initialize it lazily on first request)
def get_services(request: Request) -> ServiceContainer:
    container = getattr(request.app.state, "services", None)
    if container is None:
        db_path = getattr(request.app.state, "db_path", None)
        export_dir = getattr(request.app.state, "export_dir", None)
        seed_admin = getattr(request.app.state, "seed_admin", True)
        container = ServiceContainer(db_path=db_path, export_dir=export_dir)
        container.admin.sources.seed_default_sources()
        if seed_admin:
            container.auth.ensure_default_admin()
        request.app.state.services = container
    return container


# read the currently logged-in user dictionary from the signed session cookie (or None)
def get_optional_user(request: Request):
    services = get_services(request)
    cookie_val = request.cookies.get(SESSION_COOKIE_NAME)
    if not cookie_val:
        return None
    return services.auth.get_user_from_cookie(cookie_val)


# build a 303 See Other redirect URL with optional flash message or error query parameters
def redirect_with_message(path: str, msg: str = "", err: str = "", extra_params: dict = None):
    params = {}
    if extra_params:
        for k, v in extra_params.items():
            if v is not None and str(v) != "":
                params[k] = str(v)
    if msg:
        params["msg"] = msg
    if err:
        params["err"] = err
    target = path
    if params:
        separator = "&" if "?" in path else "?"
        target = f"{path}{separator}{urlencode(params)}"
    return RedirectResponse(url=target, status_code=303)


# render a Jinja2 template while injecting shared navigation and flash message context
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
