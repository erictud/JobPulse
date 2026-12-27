# import FastAPI router, form, and query parameter utilities
from fastapi import APIRouter, Form, Query, Request

# import lifecycle transition rules and valid statuses from Section 3.2
from app.services.application_lifecycle import ALLOWED_TRANSITIONS
from app.services.tracker_service import VALID_STATUSES
from app.web.dependencies import (
    get_optional_user,
    get_services,
    redirect_with_message,
    render_page,
)


# router handling the My Applications tracker CRUD and lifecycle workflows
router = APIRouter(tags=["applications"])


# GET /applications: render tracked job applications, status pipeline summary, and saved jobs
@router.get("/applications")
def applications_page(
    request: Request,
    status: str = Query(""),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in to view your tracked applications.")

    services = get_services(request)
    status_filter = status.strip() if status and status.strip() in VALID_STATUSES else None
    applications = services.tracker.get_applications(user["email"], status=status_filter)
    summary = services.lifecycle.get_application_summary(user["email"])
    saved_jobs = services.tracker.get_saved_jobs(user["email"])

    tracked_job_ids = set()
    for app_rec in services.tracker.get_applications(user["email"]):
        tracked_job_ids.add(app_rec["job_id"])

    # enrich each application with its allowed lifecycle transitions and status history
    for app_rec in applications:
        current_st = app_rec["status"]
        app_rec["allowed_next"] = [current_st] + ALLOWED_TRANSITIONS.get(current_st, [])
        app_rec["history"] = services.lifecycle.get_application_history(app_rec["id"])

    return render_page(
        request,
        "applications.html",
        {
            "active_nav": "applications",
            "applications": applications,
            "summary": summary,
            "saved_jobs": saved_jobs,
            "tracked_job_ids": tracked_job_ids,
            "selected_status": status_filter or "",
            "valid_statuses": VALID_STATUSES,
        },
    )


# POST /applications/track: bookmark and start tracking a job as Saved or Applied
@router.post("/applications/track")
def track_job_action(
    request: Request,
    job_id: int = Form(...),
    mode: str = Form("save"),
    notes: str = Form(""),
    next_url: str = Form("/applications"),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in to track job applications.")

    services = get_services(request)
    try:
        if str(mode).strip().lower() == "apply":
            services.lifecycle.apply_to_job(user["email"], job_id=job_id, notes=notes)
            msg = "Application marked as Applied."
        else:
            services.lifecycle.save_and_track_job(user["email"], job_id=job_id, notes=notes)
            msg = "Job added to your Application Tracker."
        return redirect_with_message(next_url or "/applications", msg=msg)
    except ValueError as exc:
        return redirect_with_message(next_url or "/applications", err=str(exc))


# POST /applications/{application_id}/update: advance status and/or update personal notes
@router.post("/applications/{application_id}/update")
def update_application_action(
    request: Request,
    application_id: int,
    status: str = Form(""),
    notes: str = Form(""),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in first.")

    services = get_services(request)
    existing = services.tracker.get_application_by_id(application_id)
    if existing is None or existing["user_email"].lower() != user["email"].lower():
        return redirect_with_message("/applications", err="Application record not found.")

    try:
        services.lifecycle.advance_status(
            application_id=application_id,
            next_status=status or existing["status"],
            notes=notes,
        )
        return redirect_with_message("/applications", msg="Application record updated.")
    except ValueError as exc:
        return redirect_with_message("/applications", err=str(exc))


# POST /applications/{application_id}/delete: remove an application record
@router.post("/applications/{application_id}/delete")
def delete_application_action(request: Request, application_id: int):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in first.")

    services = get_services(request)
    existing = services.tracker.get_application_by_id(application_id)
    if existing is None or existing["user_email"].lower() != user["email"].lower():
        return redirect_with_message("/applications", err="Application record not found.")

    services.tracker.delete_application(application_id)
    return redirect_with_message("/applications", msg="Application record deleted.")
