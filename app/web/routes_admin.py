# import FastAPI router and form helpers
from fastapi import APIRouter, Form, Request

# import web dependencies for session checks and page rendering
from app.web.dependencies import (
    get_optional_user,
    get_services,
    redirect_with_message,
    render_page,
)


# router providing administrator controls over scraping sources and user accounts
router = APIRouter(prefix="/admin", tags=["admin"])


# helper ensuring the current request comes from an authenticated admin user
def _require_admin_or_redirect(request: Request):
    user = get_optional_user(request)
    if user is None:
        return None, redirect_with_message("/login", err="Please sign in as an administrator.")
    if user.get("role") != "admin":
        return None, render_page(
            request,
            "dashboard.html",
            {
                "active_nav": "dashboard",
                "flash_err": "Access denied: administrator privileges are required.",
                "search_result": {"items": [], "total": 0, "page": 1, "per_page": 10, "total_pages": 1},
                "query": {"keywords": "", "location": "", "work_mode": "", "source": "", "sort_by": "newest"},
                "market_stats": {"total_jobs": 0, "top_skills": [], "work_modes": {}, "sources": {}},
                "sources_list": [],
                "saved_job_ids": set(),
                "tracked_status_by_job": {},
                "user_filters": [],
            },
            status_code=403,
        )
    return user, None


# GET /admin: display Admin Panel with scraping source controls and user management
@router.get("")
def admin_panel(request: Request):
    admin_user, guard_resp = _require_admin_or_redirect(request)
    if guard_resp is not None:
        return guard_resp

    services = get_services(request)
    overview = services.admin.get_system_overview()
    sources = services.admin.list_sources_with_stats()
    users = services.admin.list_users()

    return render_page(
        request,
        "admin.html",
        {
            "active_nav": "admin",
            "overview": overview,
            "sources": sources,
            "users": users,
            "admin_user": admin_user,
        },
    )


# POST /admin/sources/{source_id}/toggle: enable or disable a scraping source
@router.post("/sources/{source_id}/toggle")
def toggle_scraping_source(request: Request, source_id: int):
    _admin_user, guard_resp = _require_admin_or_redirect(request)
    if guard_resp is not None:
        return guard_resp

    services = get_services(request)
    try:
        updated = services.admin.set_source_enabled(source_id)
        state_word = "enabled" if updated["is_enabled"] else "disabled"
        return redirect_with_message(
            "/admin",
            msg=f"Source '{updated['display_name']}' is now {state_word}.",
        )
    except ValueError as exc:
        return redirect_with_message("/admin", err=str(exc))


# POST /admin/scrape: trigger scraping for one source or all enabled sources
@router.post("/scrape")
def trigger_scraping_run(
    request: Request,
    source_name: str = Form(""),
    send_alerts: str = Form(""),
    dry_run_emails: str = Form("on"),
):
    _admin_user, guard_resp = _require_admin_or_redirect(request)
    if guard_resp is not None:
        return guard_resp

    services = get_services(request)
    alerts_flag = str(send_alerts).lower() in ("true", "on", "1", "yes")
    dry_run_flag = str(dry_run_emails).lower() in ("true", "on", "1", "yes")
    clean_source = source_name.strip() if source_name and source_name.strip() != "" else None

    try:
        summary = services.admin.trigger_scraping(
            source_name=clean_source,
            send_alerts=alerts_flag,
            dry_run_emails=dry_run_flag,
        )
        if len(summary["sources_run"]) == 0:
            return redirect_with_message("/admin", err="No enabled scraping sources to run.")
        msg = (
            f"Ran {', '.join(summary['sources_run'])}: "
            f"found {summary['scraped_count']} listings, saved {summary['new_jobs_saved']} new jobs "
            f"(alerts sent: {summary['alerts_sent']})."
        )
        return redirect_with_message("/admin", msg=msg)
    except ValueError as exc:
        return redirect_with_message("/admin", err=str(exc))


# POST /admin/users/{user_id}/role: promote or demote a user account
@router.post("/users/{user_id}/role")
def change_user_role(
    request: Request,
    user_id: int,
    role: str = Form("user"),
):
    admin_user, guard_resp = _require_admin_or_redirect(request)
    if guard_resp is not None:
        return guard_resp

    services = get_services(request)
    try:
        updated = services.admin.update_user_role(admin_user["id"], user_id, role.strip())
        return redirect_with_message(
            "/admin",
            msg=f"Updated role for {updated['email']} to '{updated['role']}'.",
        )
    except ValueError as exc:
        return redirect_with_message("/admin", err=str(exc))


# POST /admin/users/{user_id}/toggle-active: activate or deactivate a user account
@router.post("/users/{user_id}/toggle-active")
def toggle_user_active_status(request: Request, user_id: int):
    admin_user, guard_resp = _require_admin_or_redirect(request)
    if guard_resp is not None:
        return guard_resp

    services = get_services(request)
    try:
        updated = services.admin.toggle_user_active(admin_user["id"], user_id)
        status_label = "activated" if updated["is_active"] else "deactivated"
        return redirect_with_message("/admin", msg=f"Account {updated['email']} {status_label}.")
    except ValueError as exc:
        return redirect_with_message("/admin", err=str(exc))
