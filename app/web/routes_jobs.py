# import FastAPI router, form, and query parameter utilities
from fastapi import APIRouter, Form, Query, Request

# import query processor from Section 3.2 and web dependencies
from app.services.query_processor import run_search_query
from app.web.dependencies import (
    get_optional_user,
    get_services,
    redirect_with_message,
    render_page,
)


# router handling the Job Dashboard, Market Statistics page, bookmarks, and alert filters
router = APIRouter(tags=["jobs"])


# GET / and GET /jobs: render the main Job Dashboard with search, stats preview, and filters
@router.get("/")
@router.get("/jobs")
def job_dashboard(
    request: Request,
    keywords: str = Query(""),
    location: str = Query(""),
    work_mode: str = Query(""),
    source: str = Query(""),
    sort_by: str = Query("newest"),
    page: int = Query(1),
):
    services = get_services(request)
    user = get_optional_user(request)

    search_result = run_search_query(
        services.search,
        raw_keywords=keywords,
        raw_location=location,
        raw_work_mode=work_mode,
        raw_source=source,
        sort_by=sort_by,
        page=page,
        per_page=10,
    )

    all_jobs = services.aggregator.load_all_jobs()
    market_stats = services.stats.calculate_all_stats(all_jobs, top_n=6)
    configured_sources = services.admin.sources.list_sources()

    saved_job_ids = set()
    tracked_status_by_job = {}
    user_filters = []
    if user is not None:
        for s in services.tracker.get_saved_jobs(user["email"]):
            saved_job_ids.add(s["job_id"])
        for a in services.tracker.get_applications(user["email"]):
            tracked_status_by_job[a["job_id"]] = a["status"]
        user_filters = services.search.get_filters(user["email"])

    return render_page(
        request,
        "dashboard.html",
        {
            "active_nav": "dashboard",
            "search_result": search_result,
            "query": search_result["query"],
            "market_stats": market_stats,
            "sources_list": configured_sources,
            "saved_job_ids": saved_job_ids,
            "tracked_status_by_job": tracked_status_by_job,
            "user_filters": user_filters,
        },
    )


# GET /statistics: display detailed IT job market statistics charts and rankings
@router.get("/statistics")
def statistics_page(request: Request):
    services = get_services(request)
    all_jobs = services.aggregator.load_all_jobs()
    stats = services.stats.calculate_all_stats(all_jobs, top_n=12)
    return render_page(
        request,
        "statistics.html",
        {
            "active_nav": "statistics",
            "stats": stats,
        },
    )


# POST /jobs/{job_id}/save: bookmark a job for the logged-in user
@router.post("/jobs/{job_id}/save")
def save_job_action(request: Request, job_id: int, next_url: str = Form("/")):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in to save job listings.")

    services = get_services(request)
    try:
        services.tracker.save_job(user["email"], job_id)
        return redirect_with_message(next_url or "/", msg="Job saved to your bookmarks.")
    except ValueError as exc:
        return redirect_with_message(next_url or "/", err=str(exc))


# POST /jobs/{job_id}/unsave: remove a job from the logged-in user's bookmarks
@router.post("/jobs/{job_id}/unsave")
def unsave_job_action(request: Request, job_id: int, next_url: str = Form("/")):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in first.")

    services = get_services(request)
    services.tracker.remove_saved_job(user["email"], job_id)
    return redirect_with_message(next_url or "/", msg="Bookmark removed.")


# POST /filters/create: create a validated, deduplicated email alert filter for the user
@router.post("/filters/create")
def create_alert_filter(
    request: Request,
    keyword: str = Form(""),
    location: str = Form(""),
    work_mode: str = Form(""),
    next_url: str = Form("/"),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in to save custom alert filters.")

    services = get_services(request)
    try:
        services.lifecycle.save_filter_preference(
            user_email=user["email"],
            keyword=keyword,
            location=location,
            work_mode=work_mode,
        )
        return redirect_with_message(next_url or "/", msg="Email alert filter saved.")
    except ValueError as exc:
        return redirect_with_message(next_url or "/", err=str(exc))


# POST /filters/{filter_id}/update: modify an existing saved alert filter owned by the user
@router.post("/filters/{filter_id}/update")
def update_alert_filter(
    request: Request,
    filter_id: int,
    keyword: str = Form(""),
    location: str = Form(""),
    work_mode: str = Form(""),
    next_url: str = Form("/account"),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in first.")

    services = get_services(request)
    existing = services.search.get_filter_by_id(filter_id)
    if existing is None or existing["user_email"].lower() != user["email"].lower():
        return redirect_with_message(next_url or "/account", err="Alert filter not found.")

    try:
        services.lifecycle.update_filter_preference(
            filter_id=filter_id,
            keyword=keyword,
            location=location,
            work_mode=work_mode,
        )
        return redirect_with_message(next_url or "/account", msg="Alert filter updated.")
    except ValueError as exc:
        return redirect_with_message(next_url or "/account", err=str(exc))


# POST /filters/{filter_id}/delete: delete a saved alert filter owned by the user
@router.post("/filters/{filter_id}/delete")
def delete_alert_filter(
    request: Request,
    filter_id: int,
    next_url: str = Form("/"),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in first.")

    services = get_services(request)
    existing = services.search.get_filter_by_id(filter_id)
    if existing is None or existing["user_email"].lower() != user["email"].lower():
        return redirect_with_message(next_url or "/", err="Alert filter not found.")

    services.search.delete_filter(filter_id)
    return redirect_with_message(next_url or "/", msg="Alert filter deleted.")
