# JobPulse

**Repository:** https://github.com/erictud/JobPulse

JobPulse is a Python web application that collects IT job listings from multiple websites, stores them in a local SQLite database without duplicates, calculates market statistics, allows multi-criteria search and personal application tracking, sends automated email job alerts, and exports summary reports in PDF and DOCX formats.

## Technologies Used

- **Language:** Python 3.11+
- **Web Backend & UI:** FastAPI, Uvicorn, Jinja2, Bootstrap 5, Bootstrap Icons
- **Database:** SQLite, SQLAlchemy 2.0 ORM
- **Web Scraping & Parsing:** Requests, BeautifulSoup4, lxml
- **Document Export:** ReportLab (PDF), python-docx (DOCX)
- **Email & Configuration:** `smtplib` / `email.message`, `python-dotenv` (`.env`)
- **Security:** Python standard library `hashlib` (`PBKDF2-HMAC-SHA256`), `hmac`, `secrets`
- **Testing:** `pytest`, `httpx` / FastAPI `TestClient`

## Project Structure

### Scraping, Statistics & Email Alerts (`app/scraping/`, `app/services/`)
- **Scraping package (`app/scraping/`)**:
  - `base.py` and `models.py`: common `BaseScraper` base class and `ScrapedJob` model.
  - `normalizer.py`: text cleanup, URL canonicalization, work mode detection (`Remote`, `Hybrid`, `On-site`), skill extraction, and duplicate removal.
  - `scrapers/`: site scrapers for `python_org`, `remoteok`, and `weworkremotely`.
  - `registry.py`, `exporter.py`, `__main__.py`: multi-source runner and CSV/JSON CLI export.
- **Core services (`app/services/`)**:
  - `aggregation_service.py`: saves normalized jobs to SQLite (`jobpulse.db`) without duplicates and runs the scrape -> save -> alert pipeline.
  - `statistics_service.py`: calculates top skills, work mode breakdown, jobs per source, top locations, and top companies.
  - `email_service.py`: matches newly scraped jobs against users' saved alert filters and sends email notifications via `smtplib`.

### Search & Application Tracker (`app/services/`)
- `search_service.py`: multi-criteria search (keywords, location, work mode, source) and CRUD for custom email alert filters.
- `tracker_service.py`: CRUD for bookmarked jobs and tracked applications (`Saved`, `Applied`, `Interview`, `Offer`, `Rejected`).
- `query_processor.py`: input normalization, sorting (`newest`, `oldest`, `title`, `company`), and pagination.
- `application_lifecycle.py`: status transition validation (`ALLOWED_TRANSITIONS`), status history logging, summary counts, and filter deduplication.

### Database, Authentication & Admin (`app/database/`, `app/auth/`)
- **Database (`app/database/`)**:
  - `connection.py`: SQLAlchemy 2.0 SQLite engine and `DatabaseManager` session helper.
  - `models.py`: ORM models (`User`, `UserSession`, `ScrapingSource`, `Job`, `SavedFilter`, `SavedJob`, `Application`, `ApplicationHistory`).
  - `repositories.py`: repository classes for users, sessions, scraping sources, jobs, and alert-eligible filters.
- **Auth & Admin (`app/auth/`)**:
  - `security.py`: PBKDF2-HMAC-SHA256 password hashing and HMAC-SHA256 signed session cookies.
  - `auth_service.py`: registration, login/logout sessions, profile and password updates, and default admin setup.
  - `admin_service.py`: enable/disable scraping sources, trigger scraping runs, and manage user roles and account status.

### Web Interface & Document Exports (`app/documents/`, `app/web/`, `app/templates/`, `app/main.py`)
- **Report exports (`app/documents/`)**: ReportLab PDF (`pdf_exporter.py`) and `python-docx` DOCX (`docx_exporter.py`) summary reports coordinated by `report_service.py` and written to `exports/`.
- **Web app (`app/web/`, `app/templates/`, `app/main.py`)**: FastAPI routers (`routes_auth.py`, `routes_jobs.py`, `routes_applications.py`, `routes_admin.py`, `routes_reports.py`) and Bootstrap 5 Jinja2 templates.

### Tests (`tests/`)
- Offline HTML sample pages (`tests/fixtures/*.html`) for testing all scrapers without network access.
- Unit and integration tests covering repositories, authentication, search, application lifecycle, PDF/DOCX exports, and FastAPI endpoints via `TestClient`.

## Setup & Usage

1. Create a virtual environment and install dependencies:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. (Optional) Copy `.env.example` to `.env` to customize `SECRET_KEY`, default admin credentials, or SMTP settings:
   ```bash
   cp .env.example .env
   ```

3. Start the web server:
   ```bash
   uvicorn app.main:app --reload
   ```
   Open `http://127.0.0.1:8000` in your browser:
   - `/` - Job Dashboard (search, filter, bookmark/track jobs, alert filters, PDF/DOCX export)
   - `/statistics` - Market Statistics
   - `/applications` - My Applications (status tracking, notes, history, PDF/DOCX export)
   - `/account` - Account Settings
   - `/admin` - Admin Panel (default local login: `admin@jobpulse.local` / `Admin123!`)

4. Populate the local database with jobs:
   - Sign in as admin at `/login`, open `/admin`, and click **Run All Enabled Scrapers**;
   - Or run from the terminal:
     ```bash
     python3 -m app.services --run --dry-run
     ```

5. Other CLI commands:
   ```bash
   python3 -m app.scraping --list
   python3 -m app.scraping --sources python_org -o exports/jobs.csv
   python3 -m app.services --stats
   ```

6. Run the test suite:
   ```bash
   pytest -v
   ```

## Team Contributions

- **Tudorica Eric-Emanuel (`erictud`)**:
  - Designed and implemented the scraping package (`app/scraping/`): `BaseScraper`, `ScrapedJob`, text/URL/skill normalization and deduplication, and concrete scrapers for `python.org`, `RemoteOK`, and `We Work Remotely`, plus CSV/JSON CLI export.
  - Implemented data aggregation into SQLite (`aggregation_service.py`), job market statistics (`statistics_service.py`), and SMTP email alert matching/dispatch (`email_service.py`).
  - Implemented multi-criteria search, query processing/pagination, bookmark & application CRUD, and application status lifecycle tracking (`search_service.py`, `query_processor.py`, `tracker_service.py`, `application_lifecycle.py`).

- **Serban-Pascu Robert (`roby0609`)**:
  - Implemented the SQLAlchemy 2.0 database layer (`app/database/`): `DatabaseManager`, ORM models mapped to the shared SQLite schema, and dedicated repository classes (`UserRepository`, `SessionRepository`, `SourceRepository`, `JobRepository`, `ActivityRepository`).
  - Implemented authentication, session management, account settings, and admin controls (`app/auth/`): PBKDF2 password hashing, HMAC-signed HTTP-only session cookies, email-change cascading, and scraping source management.
  - Implemented downloadable PDF and DOCX summary report generators (`app/documents/`) using ReportLab and `python-docx`.
  - Built the FastAPI web application, modular routers, and Bootstrap 5 Jinja2 templates (`app/main.py`, `app/web/`, `app/templates/`, `app/static/`), plus the offline HTML fixtures and `pytest` / `TestClient` test suite (`tests/`).

## Challenges & Solutions

- **Inconsistent HTML structures and noisy listings across job boards**: Different job sites mix sponsored ads, salary badges inside location elements (e.g., RemoteOK), or tracking parameters in URLs (`?utm_source=...`). We solved this by sharing a common `BaseScraper` interface, stripping query/anchor strings in `fix_url()`, filtering non-job rows in each site parser, and deduplicating entries by canonical URL before inserting into SQLite.
- **Sharing one SQLite database between `sqlite3` services and SQLAlchemy ORM**: Since the scraping/search/tracker services and the auth/admin repositories were developed in parallel on separate branches, keeping schemas compatible was important. We mapped the SQLAlchemy ORM models directly onto the exact table and column names used by the services, enabled `PRAGMA foreign_keys=ON`, and propagated account email updates across `saved_filters`, `saved_jobs`, and `applications` inside a single transaction.
- **Reliable automated testing without external internet dependency**: Live job boards change frequently and can rate-limit automated tests. We saved representative offline HTML sample pages under `tests/fixtures/` and configured `pytest` fixtures with isolated temporary SQLite databases and export folders so the entire test suite runs deterministically offline.
- **Cross-version Python compatibility for password hashing and sessions**: Instead of relying on native C extensions that frequently break on newer Python versions, we implemented salted `PBKDF2-HMAC-SHA256` hashing and `HMAC-SHA256` signed cookies backed by SQLite sessions using Python's standard library.
- **Readable multi-page PDF and DOCX tables**: Long job titles and skill lists easily overflow fixed PDF columns. We used ReportLab Platypus `Paragraph` cells inside landscape A4 tables with repeated header rows and `python-docx` grid tables so exported reports stay readable regardless of content length.
