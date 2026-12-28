import os

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.scraping.models import ScrapedJob
from app.services.aggregation_service import AggregationService

FIXTURES_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")


@pytest.fixture
def fixtures_dir():
    return FIXTURES_DIR


@pytest.fixture
def temp_db_path(tmp_path):
    return str(tmp_path / "test_jobpulse.db")


@pytest.fixture
def temp_export_dir(tmp_path):
    out = tmp_path / "exports"
    out.mkdir(parents=True, exist_ok=True)
    return str(out)


@pytest.fixture
def seeded_db_path(temp_db_path):
    """Create a temporary SQLite database pre-populated with sample job listings."""
    aggregator = AggregationService(db_path=temp_db_path)
    sample_jobs = [
        ScrapedJob(
            title="Backend Python Developer",
            company="AlphaTech",
            location="Bucharest, Romania",
            work_mode="Hybrid",
            skills=["Python", "FastAPI", "PostgreSQL", "Docker"],
            url="https://example.com/jobs/backend-python-1",
            source="python_org",
        ),
        ScrapedJob(
            title="Remote DevOps Engineer",
            company="CloudNine",
            location="Europe",
            work_mode="Remote",
            skills=["Docker", "Kubernetes", "Terraform", "AWS"],
            url="https://example.com/jobs/remote-devops-2",
            source="remoteok",
        ),
        ScrapedJob(
            title="Frontend React & TypeScript Engineer",
            company="PixelCraft",
            location="Cluj-Napoca",
            work_mode="On-site",
            skills=["React", "TypeScript", "CSS"],
            url="https://example.com/jobs/frontend-react-3",
            source="weworkremotely",
        ),
    ]
    aggregator.save_jobs(sample_jobs)
    return temp_db_path


@pytest.fixture
def client(seeded_db_path, temp_export_dir):
    """FastAPI TestClient backed by an isolated seeded database and export directory."""
    test_app = create_app(
        db_path=seeded_db_path,
        export_dir=temp_export_dir,
        seed_admin=True,
    )
    with TestClient(test_app) as test_client:
        yield test_client
