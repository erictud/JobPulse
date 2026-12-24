# JobPulse

Python web application for collecting IT job listings, tracking applications, and viewing job market stats.

## What Was Done (Scraping Package)

- Created the `app/scraping/` package with a common `BaseScraper` class (`base.py`) and `ScrapedJob` model (`models.py`).
- Added helper functions in `normalizer.py` to clean text, fix URLs, detect work mode (`Remote`, `Hybrid`, `On-site`), extract tech skills, and remove duplicate jobs.
- Implemented site scrapers under `app/scraping/scrapers/`:
  - `python_org` (Python.org Job Board)
  - `remoteok` (RemoteOK)
  - `weworkremotely` (We Work Remotely)
- Added `registry.py` to manage and run multiple scrapers together.
- Added `exporter.py` and `__main__.py` to export scraped jobs to CSV or JSON files.

## How to Run

1. Install dependencies (inside your virtual environment):
   ```bash
   pip install -r requirements.txt
   ```

2. List available scraping sources:
   ```bash
   python3 -m app.scraping --list
   ```

3. Run the scrapers and export results to CSV (default `exports/scraped_jobs.csv`):
   ```bash
   python3 -m app.scraping
   ```

   Or pick specific sources / output file (`.csv` or `.json`):
   ```bash
   python3 -m app.scraping --sources python_org -o exports/jobs.csv
   python3 -m app.scraping --sources python_org -o exports/jobs.json
   ```
