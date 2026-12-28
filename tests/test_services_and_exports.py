import os

import pytest
from docx import Document

from app.documents.report_service import ReportService
from app.services.application_lifecycle import ApplicationLifecycleService
from app.services.email_service import EmailAlertService
from app.services.query_processor import run_search_query
from app.services.search_service import SearchService
from app.services.statistics_service import StatisticsService


def test_multi_criteria_search_and_query_processor(seeded_db_path):
    search = SearchService(db_path=seeded_db_path)

    result = run_search_query(
        search,
        raw_keywords="docker",
        raw_work_mode="remote",
        sort_by="newest",
        page=1,
        per_page=10,
    )
    assert result["total"] == 1
    assert result["items"][0]["company"] == "CloudNine"

    all_result = run_search_query(search, sort_by="company", per_page=2, page=1)
    assert all_result["total"] == 3
    assert all_result["total_pages"] == 2
    assert all_result["items"][0]["company"] == "AlphaTech"


def test_application_lifecycle_transitions_and_filter_dedup(seeded_db_path):
    lifecycle = ApplicationLifecycleService(db_path=seeded_db_path)
    jobs = lifecycle.search_service.search_jobs()
    target_job_id = jobs[0]["id"]

    rec = lifecycle.save_and_track_job("candidate@example.com", job_id=target_job_id, notes="Bookmarked")
    assert rec["status"] == "Saved"

    with pytest.raises(ValueError):
        lifecycle.advance_status(rec["id"], "Offer")

    rec = lifecycle.advance_status(rec["id"], "Applied", notes="CV submitted")
    rec = lifecycle.advance_status(rec["id"], "Interview", notes="Technical round")
    rec = lifecycle.advance_status(rec["id"], "Offer", notes="Offer received")
    assert rec["status"] == "Offer"

    history = lifecycle.get_application_history(rec["id"])
    assert [h["new_status"] for h in history] == ["Saved", "Applied", "Interview", "Offer"]

    summary = lifecycle.get_application_summary("candidate@example.com")
    assert summary["total"] == 1
    assert summary["Offer"] == 1

    f1 = lifecycle.save_filter_preference("candidate@example.com", keyword="Python, Docker", work_mode="remote")
    f2 = lifecycle.save_filter_preference("candidate@example.com", keyword="python, docker", work_mode="Remote")
    assert f1["id"] == f2["id"]


def test_statistics_and_dry_run_email_alerts(seeded_db_path):
    search = SearchService(db_path=seeded_db_path)
    jobs = search.search_jobs()

    stats = StatisticsService().calculate_all_stats(jobs)
    assert stats["total_jobs"] == 3
    assert stats["work_modes"]["Remote"] == 1
    assert stats["work_modes"]["Hybrid"] == 1

    email_service = EmailAlertService()
    filters = [{"user_email": "dev@example.com", "keyword": "kubernetes", "location": "", "work_mode": "Remote"}]
    sent = email_service.process_alerts(jobs, filters, dry_run=True)
    assert sent == 1


def test_pdf_and_docx_report_generation(seeded_db_path, temp_export_dir):
    lifecycle = ApplicationLifecycleService(db_path=seeded_db_path)
    jobs = lifecycle.search_service.search_jobs()
    lifecycle.apply_to_job("reporter@example.com", job_id=jobs[0]["id"], notes="Sent portfolio")

    reports = ReportService(db_path=seeded_db_path, export_dir=temp_export_dir)

    jobs_pdf = reports.generate_jobs_report(fmt="pdf", keywords="docker")
    assert os.path.exists(jobs_pdf["path"])
    with open(jobs_pdf["path"], "rb") as f:
        assert f.read(4) == b"%PDF"

    jobs_docx = reports.generate_jobs_report(fmt="docx")
    assert os.path.exists(jobs_docx["path"])
    parsed_jobs_doc = Document(jobs_docx["path"])
    assert len(parsed_jobs_doc.tables) >= 1

    apps_pdf = reports.generate_applications_report(
        user_email="reporter@example.com",
        user_name="Reporter User",
        fmt="pdf",
    )
    assert os.path.exists(apps_pdf["path"])
    with open(apps_pdf["path"], "rb") as f:
        assert f.read(4) == b"%PDF"

    apps_docx = reports.generate_applications_report(
        user_email="reporter@example.com",
        user_name="Reporter User",
        fmt="docx",
    )
    assert os.path.exists(apps_docx["path"])
    parsed_apps_doc = Document(apps_docx["path"])
    assert len(parsed_apps_doc.tables) == 2
