import os

from app.scraping.normalizer import clean_text, find_skills, fix_url, get_work_mode, remove_duplicates
from app.scraping.scrapers.python_org import PythonOrgScraper
from app.scraping.scrapers.remoteok import RemoteOkScraper
from app.scraping.scrapers.weworkremotely import WeWorkRemotelyScraper


def _read_fixture(fixtures_dir, filename):
    with open(os.path.join(fixtures_dir, filename), "r", encoding="utf-8") as f:
        return f.read()


def test_normalizer_helpers():
    assert clean_text("  Senior   Python \n Developer  ") == "Senior Python Developer"
    assert fix_url("/jobs/42/?utm_source=rss#apply", "https://www.python.org") == "https://www.python.org/jobs/42"
    assert get_work_mode("Bucharest (Hybrid)") == "Hybrid"
    assert get_work_mode("Work from home anywhere") == "Remote"
    assert get_work_mode("In-office role") == "On-site"

    skills = find_skills("FastAPI developer with Postgres and k8s", extra_tags=["Docker", "Full-time"])
    assert "FastAPI" in skills
    assert "PostgreSQL" in skills
    assert "Kubernetes" in skills
    assert "Docker" in skills
    assert "Full-time" not in skills


def test_python_org_scraper_offline_html_and_deduplication(fixtures_dir):
    html = _read_fixture(fixtures_dir, "python_org_sample.html")
    scraper = PythonOrgScraper()
    raw_jobs = scraper.parse_html(html)
    assert len(raw_jobs) == 3

    unique_jobs, dup_count = remove_duplicates(raw_jobs)
    assert len(unique_jobs) == 2
    assert dup_count == 1

    first = unique_jobs[0]
    assert first.title == "Senior Backend Engineer (FastAPI & Docker)"
    assert first.company == "CloudScale Labs"
    assert first.work_mode == "Remote"
    assert first.url == "https://www.python.org/jobs/7101"
    assert "Python" in first.skills
    assert "FastAPI" in first.skills
    assert "Docker" in first.skills

    second = unique_jobs[1]
    assert second.company == "FinData Bucharest"
    assert second.work_mode == "Hybrid"


def test_remoteok_scraper_offline_html_skips_ads_and_salaries(fixtures_dir):
    html = _read_fixture(fixtures_dir, "remoteok_sample.html")
    scraper = RemoteOkScraper()
    jobs = scraper.parse_html(html)

    assert len(jobs) == 2
    assert jobs[0].title == "Full-Stack Python & React Developer"
    assert jobs[0].company == "Nebula Systems"
    assert jobs[0].location == "Europe"
    assert "$" not in jobs[0].location
    assert "React" in jobs[0].skills
    assert jobs[1].company == "InfraPulse"
    assert "Terraform" in jobs[1].skills


def test_weworkremotely_scraper_offline_html_skips_view_all(fixtures_dir):
    html = _read_fixture(fixtures_dir, "weworkremotely_sample.html")
    scraper = WeWorkRemotelyScraper()
    jobs = scraper.parse_html(html)

    assert len(jobs) == 1
    assert jobs[0].title == "Django Platform Engineer"
    assert jobs[0].company == "Acme Cloud"
    assert jobs[0].work_mode == "Remote"
    assert "Django" in jobs[0].skills
    assert "PostgreSQL" in jobs[0].skills
