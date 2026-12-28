from fastapi import APIRouter, Form, Request

from app.web.dependencies import (
    get_optional_user,
    get_services,
    redirect_with_message,
    render_page,
)

router = APIRouter(prefix="/admin", tags=["admin"])


def _require_admin(request: Request):
    """Return (user, None) for admins, or (None, response) for unauthorized requests."""
    user = get_optional_user(request)
    if user is None:
        return None, redirect_with_message("/login", err="Please sign in as an administrator.")
    if user.get("role") != "admin":
        return None, render_page(request, "forbidden.html", status_code=403)
    return user, None


@router.get("")
def admin_panel(request: Request):
    admin_user, guard_resp = _require_admin(request)
    if guard_resp is not None:
        return guard_resp

    services = get_services(request)
    return render_page(
        request,
        "admin.html",
        {
            "active_nav": "admin",
            "overview": services.admin.get_system_overview(),
            "sources": services.admin.list_sources_with_stats(),
            "users": services.admin.list_users(),
            "admin_user": admin_user,
        },
    )


@router.post("/sources/{source_id}/toggle")
def toggle_scraping_source(request: Request, source_id: int):
    _admin_user, guard_resp = _require_admin(request)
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


@router.post("/scrape")
def trigger_scraping_run(
    request: Request,
    source_name: str = Form(""),
    send_alerts: str = Form(""),
    dry_run_emails: str = Form(""),
):
    _admin_user, guard_resp = _require_admin(request)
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


@router.post("/users/{user_id}/role")
def change_user_role(
    request: Request,
    user_id: int,
    role: str = Form("user"),
):
    admin_user, guard_resp = _require_admin(request)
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


@router.post("/users/{user_id}/toggle-active")
def toggle_user_active_status(request: Request, user_id: int):
    admin_user, guard_resp = _require_admin(request)
    if guard_resp is not None:
        return guard_resp

    services = get_services(request)
    try:
        updated = services.admin.toggle_user_active(admin_user["id"], user_id)
        status_label = "activated" if updated["is_active"] else "deactivated"
        return redirect_with_message("/admin", msg=f"Account {updated['email']} {status_label}.")
    except ValueError as exc:
        return redirect_with_message("/admin", err=str(exc))
