# JobPulse

Python web application for collecting IT job listings, tracking applications, and viewing job market stats.

## What Was Done (Section 3.1 — Scraper, Statistics & Email Alert Module)

### Scraping Package (`app/scraping/`)
- Common `BaseScraper` class (`base.py`) and `ScrapedJob` model (`models.py`).
- Helper functions in `normalizer.py` to clean text, fix URLs, detect work mode (`Remote`, `Hybrid`, `On-site`), extract tech skills, and remove duplicate jobs.
- Site scrapers under `app/scraping/scrapers/`: `python_org`, `remoteok`, and `weworkremotely`.
- Simple `registry.py` to run multiple scrapers together, plus `exporter.py` and `__main__.py` to export results to CSV or JSON.

### Services (`app/services/`)
- `aggregation_service.py`: saves scraped jobs into a local SQLite database (`jobpulse.db`) without duplicates, manages saved user alert filters, and runs the full scrape -> save -> alert pipeline.
- `statistics_service.py`: calculates market statistics (top requested skills/technologies, work mode breakdown, jobs per source, top locations, and top companies).
- `email_service.py`: matches newly scraped jobs against users' saved filter criteria and sends alert emails using `smtplib` with credentials from `.env` (see `.env.example`).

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

4. Run the full Section 3.1 pipeline (SQLite storage, stats, and email alerts):
   ```bash
   # Add a saved alert filter for a user
   python3 -m app.services --add-filter student@example.com --keyword python --work-mode Remote

   # Scrape jobs into jobpulse.db and preview matching alert emails (remove --dry-run to send via SMTP)
   python3 -m app.services --run --dry-run

   # Show market statistics from the local SQLite database or from a CSV file
   python3 -m app.services --stats
   python3 -m app.services --stats-csv exports/scraped_jobs.csv
   ```
