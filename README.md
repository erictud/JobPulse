# JobPulse

Python web application for collecting IT job listings, tracking applications, and viewing job market stats.

## What Was Done

### Section 3.1 — Scraper, Statistics & Email Alert Module

**Scraping Package (`app/scraping/`)**
- Common `BaseScraper` class (`base.py`) and `ScrapedJob` model (`models.py`).
- Helper functions in `normalizer.py` to clean text, fix URLs, detect work mode (`Remote`, `Hybrid`, `On-site`), extract tech skills, and remove duplicate jobs.
- Site scrapers under `app/scraping/scrapers/`: `python_org`, `remoteok`, and `weworkremotely`.
- Simple `registry.py` to run multiple scrapers together, plus `exporter.py` and `__main__.py` to export results to CSV or JSON.

**Services (`app/services/`)**
- `aggregation_service.py`: saves scraped jobs into a local SQLite database (`jobpulse.db`) without duplicates, manages saved user alert filters, and runs the full scrape -> save -> alert pipeline.
- `statistics_service.py`: calculates market statistics (top requested skills/technologies, work mode breakdown, jobs per source, top locations, and top companies).
- `email_service.py`: matches newly scraped jobs against users' saved filter criteria and sends alert emails using `smtplib` with credentials from `.env` (see `.env.example`).

### Section 3.2 — Search & Application Tracker Module (`app/services/`)
- `search_service.py`: multi-criteria filtering over stored jobs (keywords, location, work mode, source) and full CRUD for custom alert filters (`create_filter`, `get_filters`, `update_filter`, `delete_filter`).
- `tracker_service.py`: full CRUD for saved jobs (`save_job`, `get_saved_jobs`, `remove_saved_job`) and application tracking records (`create_application`, `get_applications`, `update_application`, `delete_application`) supporting statuses `Saved`, `Applied`, `Interview`, `Offer`, and `Rejected`.
- `query_processor.py`: dedicated search query processor that cleans raw form inputs, normalizes keywords and work mode, sorts results (`newest`, `oldest`, `title`, `company`), and paginates them.
- `application_lifecycle.py`: manages the lifecycle of user applications (`save_and_track_job`, `apply_to_job`, `advance_status` with allowed transition checks and status history, `get_application_summary`) and validated/deduplicated filter preferences (`save_filter_preference`, `update_filter_preference`, `clear_user_filters`).

## How to Run

1. Install dependencies (inside your virtual environment):
   ```bash
   pip install -r requirements.txt
   ```

2. (Optional) Copy `.env.example` to `.env` and fill in your SMTP settings for sending real emails:
   ```bash
   cp .env.example .env
   ```

3. Scrape jobs directly to CSV or JSON:
   ```bash
   python3 -m app.scraping --list
   python3 -m app.scraping
   python3 -m app.scraping --sources python_org -o exports/jobs.csv
   python3 -m app.scraping --sources python_org -o exports/jobs.json
   ```

4. Run the Section 3.1 pipeline (SQLite storage, stats, and email alerts):
   ```bash
   # Add a saved alert filter for a user
   python3 -m app.services --add-filter student@example.com --keyword python --work-mode Remote

   # Scrape jobs into jobpulse.db and preview matching alert emails (remove --dry-run to send via SMTP)
   python3 -m app.services --run --dry-run

   # Show market statistics from the local SQLite database or from a CSV file
   python3 -m app.services --stats
   python3 -m app.services --stats-csv exports/scraped_jobs.csv
   ```

5. Use the Section 3.2 search, query processor, and application lifecycle services from Python (or FastAPI routes):
   ```python
   from app.services import ApplicationLifecycleService, SearchService, run_search_query

   search = SearchService()
   results = run_search_query(search, raw_keywords="python, docker", raw_work_mode="Remote", sort_by="newest", page=1)

   lifecycle = ApplicationLifecycleService()
   app_record = lifecycle.save_and_track_job("student@example.com", job_id=1, notes="Interesting role")
   lifecycle.apply_to_job("student@example.com", job_id=1)
   lifecycle.advance_status(app_record["id"], "Interview", notes="First interview booked")
   lifecycle.save_filter_preference("student@example.com", keyword="python", work_mode="Remote")
   ```
