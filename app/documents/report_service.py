# import datetime, os, and re to create safe export file names inside exports/
from datetime import datetime
import os
import re

# import PDF and DOCX export functions
from app.documents.docx_exporter import export_applications_to_docx, export_jobs_to_docx
from app.documents.pdf_exporter import export_applications_to_pdf, export_jobs_to_pdf
# import backend services for querying jobs, statistics, and user applications
from app.services.application_lifecycle import ApplicationLifecycleService
from app.services.query_processor import parse_search_query, sort_jobs
from app.services.search_service import SearchService
from app.services.statistics_service import StatisticsService
from app.services.tracker_service import TrackerService


# sanitize an email or label so it can safely appear in an exported filename
def _safe_slug(text):
    slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", str(text or "report")).strip("_")
    return slug or "report"


# service coordinating data retrieval and PDF/DOCX report generation
class ReportService:
    def __init__(self, db_path=None, export_dir=None):
        self.db_path = db_path
        self.export_dir = export_dir or os.environ.get("EXPORT_DIR", "exports")
        self.search_service = SearchService(db_path=db_path)
        self.stats_service = StatisticsService()
        self.tracker_service = TrackerService(db_path=db_path)
        self.lifecycle_service = ApplicationLifecycleService(db_path=db_path)

    # build a jobs summary report in PDF or DOCX format and write it to the local export folder
    def generate_jobs_report(
        self,
        fmt="pdf",
        keywords="",
        location="",
        work_mode="",
        source="",
        sort_by="newest",
        output_dir=None,
    ):
        clean_fmt = str(fmt or "pdf").strip().lower()
        if clean_fmt not in ("pdf", "docx"):
            raise ValueError("Unsupported report format. Choose 'pdf' or 'docx'.")

        parsed = parse_search_query(
            raw_keywords=keywords,
            raw_location=location,
            raw_work_mode=work_mode,
            raw_source=source,
            sort_by=sort_by,
        )
        matched_jobs = self.search_service.search_jobs(
            keywords=parsed["keywords"],
            location=parsed["location"],
            work_mode=parsed["work_mode"],
            source=parsed["source"],
        )
        ordered_jobs = sort_jobs(matched_jobs, sort_by=parsed["sort_by"])
        stats = self.stats_service.calculate_all_stats(ordered_jobs, top_n=10)

        target_dir = output_dir or self.export_dir
        os.makedirs(target_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"jobpulse_jobs_summary_{stamp}.{clean_fmt}"
        output_path = os.path.join(target_dir, filename)

        if clean_fmt == "pdf":
            saved_path = export_jobs_to_pdf(ordered_jobs, stats, output_path, filters_used=parsed)
        else:
            saved_path = export_jobs_to_docx(ordered_jobs, stats, output_path, filters_used=parsed)

        return {
            "path": saved_path,
            "filename": filename,
            "format": clean_fmt,
            "job_count": len(ordered_jobs),
        }

    # build a personal applications report in PDF or DOCX format and write it to exports/
    def generate_applications_report(
        self,
        user_email,
        user_name="",
        fmt="pdf",
        status_filter=None,
        output_dir=None,
    ):
        clean_fmt = str(fmt or "pdf").strip().lower()
        if clean_fmt not in ("pdf", "docx"):
            raise ValueError("Unsupported report format. Choose 'pdf' or 'docx'.")

        applications = self.tracker_service.get_applications(user_email, status=status_filter)
        summary = self.lifecycle_service.get_application_summary(user_email)

        target_dir = output_dir or self.export_dir
        os.makedirs(target_dir, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        user_slug = _safe_slug(user_email.split("@")[0] if "@" in str(user_email) else user_email)
        filename = f"jobpulse_applications_{user_slug}_{stamp}.{clean_fmt}"
        output_path = os.path.join(target_dir, filename)

        if clean_fmt == "pdf":
            saved_path = export_applications_to_pdf(
                user_email=user_email,
                applications=applications,
                summary=summary,
                output_path=output_path,
                user_name=user_name,
            )
        else:
            saved_path = export_applications_to_docx(
                user_email=user_email,
                applications=applications,
                summary=summary,
                output_path=output_path,
                user_name=user_name,
            )

        return {
            "path": saved_path,
            "filename": filename,
            "format": clean_fmt,
            "application_count": len(applications),
        }
