# import FastAPI router, query helpers, and FileResponse for downloadable PDF/DOCX exports
from fastapi import APIRouter, Query, Request
from fastapi.responses import FileResponse

# import web dependencies
from app.web.dependencies import get_optional_user, get_services, redirect_with_message


# MIME media types for downloadable PDF and DOCX reports
MEDIA_TYPES = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}

router = APIRouter(prefix="/reports", tags=["reports"])


# GET /reports/jobs: generate and download a PDF or DOCX report of filtered job listings
@router.get("/jobs")
def download_jobs_report(
    request: Request,
    fmt: str = Query("pdf"),
    keywords: str = Query(""),
    location: str = Query(""),
    work_mode: str = Query(""),
    source: str = Query(""),
    sort_by: str = Query("newest"),
):
    services = get_services(request)
    clean_fmt = str(fmt or "pdf").strip().lower()
    if clean_fmt not in MEDIA_TYPES:
        return redirect_with_message("/", err="Unsupported export format. Choose PDF or DOCX.")

    report = services.reports.generate_jobs_report(
        fmt=clean_fmt,
        keywords=keywords,
        location=location,
        work_mode=work_mode,
        source=source,
        sort_by=sort_by,
    )
    return FileResponse(
        path=report["path"],
        filename=report["filename"],
        media_type=MEDIA_TYPES[clean_fmt],
    )


# GET /reports/applications: generate and download a PDF or DOCX summary of personal applications
@router.get("/applications")
def download_applications_report(
    request: Request,
    fmt: str = Query("pdf"),
    status: str = Query(""),
):
    user = get_optional_user(request)
    if user is None:
        return redirect_with_message("/login", err="Please sign in to export your applications report.")

    services = get_services(request)
    clean_fmt = str(fmt or "pdf").strip().lower()
    if clean_fmt not in MEDIA_TYPES:
        return redirect_with_message("/applications", err="Unsupported export format. Choose PDF or DOCX.")

    status_filter = status.strip() if status and status.strip() != "" else None
    report = services.reports.generate_applications_report(
        user_email=user["email"],
        user_name=user["full_name"],
        fmt=clean_fmt,
        status_filter=status_filter,
    )
    return FileResponse(
        path=report["path"],
        filename=report["filename"],
        media_type=MEDIA_TYPES[clean_fmt],
    )
