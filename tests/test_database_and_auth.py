import pytest

from app.auth.admin_service import AdminService
from app.auth.auth_service import AuthService
from app.auth.security import hash_password, sign_cookie_value, unsign_cookie_value, verify_password
from app.database.repositories import JobRepository, SourceRepository
from app.scraping.models import ScrapedJob
from app.services.application_lifecycle import ApplicationLifecycleService


def test_password_hashing_and_cookie_signing():
    hashed = hash_password("MySecurePass123")
    assert hashed.startswith("pbkdf2_sha256$")
    assert verify_password("MySecurePass123", hashed) is True
    assert verify_password("WrongPassword", hashed) is False

    signed = sign_cookie_value("token_abc", secret_key="unit-test-secret")
    assert unsign_cookie_value(signed, secret_key="unit-test-secret") == "token_abc"
    assert unsign_cookie_value(signed + "tampered", secret_key="unit-test-secret") is None


def test_user_registration_login_session_and_email_cascade(seeded_db_path):
    auth = AuthService(db_path=seeded_db_path)
    lifecycle = ApplicationLifecycleService(db_path=seeded_db_path)

    user = auth.register_user(
        email="Student@Example.com",
        full_name="Student One",
        password="Password123",
        confirm_password="Password123",
    )
    assert user["email"] == "student@example.com"
    assert user["role"] == "user"

    with pytest.raises(ValueError):
        auth.register_user(
            email="student@example.com",
            full_name="Duplicate",
            password="Password123",
        )

    login_data = auth.login_user("student@example.com", "Password123")
    resolved = auth.get_user_from_cookie(login_data["cookie_value"])
    assert resolved is not None
    assert resolved["email"] == "student@example.com"

    # Save an application and alert filter, then change email and check cascade update.
    jobs = JobRepository(db_path=seeded_db_path).list_all()
    lifecycle.save_and_track_job("student@example.com", job_id=jobs[0]["id"], notes="Initial note")
    lifecycle.save_filter_preference("student@example.com", keyword="python", work_mode="Hybrid")

    updated_user = auth.update_account(
        user_id=user["id"],
        full_name="Student Renamed",
        email="new.student@example.com",
        email_alerts_enabled=False,
    )
    assert updated_user["email"] == "new.student@example.com"
    assert updated_user["email_alerts_enabled"] is False

    apps_after = lifecycle.tracker_service.get_applications("new.student@example.com")
    filters_after = lifecycle.search_service.get_filters("new.student@example.com")
    assert len(apps_after) == 1
    assert len(filters_after) == 1

    assert auth.change_password(user["id"], "Password123", "NewPass456", "NewPass456") is True
    assert auth.logout_cookie(login_data["cookie_value"]) is True
    assert auth.get_user_from_cookie(login_data["cookie_value"]) is None


def test_admin_service_sources_and_offline_trigger(temp_db_path, monkeypatch):
    admin = AdminService(db_path=temp_db_path)
    sources = admin.list_sources_with_stats()
    assert len(sources) == 3

    for src in sources:
        if src["name"] != "python_org":
            admin.set_source_enabled(src["id"], enabled=False)

    enabled_names = SourceRepository(db_path=temp_db_path).list_enabled_names()
    assert enabled_names == ["python_org"]

    class DummyScraper:
        def scrape(self, url=None, existing_keys=None):
            return [
                ScrapedJob(
                    title="Offline Scraped Python Role",
                    company="MockCo",
                    location="Remote",
                    work_mode="Remote",
                    skills=["Python", "FastAPI"],
                    url="https://mock.example/jobs/99",
                    source="python_org",
                )
            ]

    monkeypatch.setattr("app.auth.admin_service.get_scraper", lambda _name: DummyScraper())
    summary = admin.trigger_scraping(send_alerts=True, dry_run_emails=True)
    assert summary["sources_run"] == ["python_org"]
    assert summary["new_jobs_saved"] == 1
    assert summary["total_jobs_in_db"] == 1
