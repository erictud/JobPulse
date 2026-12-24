# import csv so we can also read jobs from an exported csv file
import csv
# import os to check environment variables and file paths
import os
# import sqlite3 from python standard library to talk to the local database
import sqlite3

# import our scraping runner from the scraping package
from app.scraping.registry import scrape_all


# service class that aggregates scraped jobs and saves them in sqlite
class AggregationService:
    # constructor sets the sqlite database path
    def __init__(self, db_path=None):
        # use the given path, or DATABASE_PATH env variable, or default jobpulse.db
        if db_path is not None:
            self.db_path = db_path
        else:
            self.db_path = os.environ.get("DATABASE_PATH", "jobpulse.db")
        # make sure the database tables exist when the service starts
        self.init_db()

    # open a connection to the local sqlite database
    def _connect(self):
        # connect to the sqlite file
        conn = sqlite3.connect(self.db_path)
        # return rows that behave like dictionaries (access columns by name)
        conn.row_factory = sqlite3.Row
        # return the connection object
        return conn

    # create the jobs and saved_filters tables if they do not exist yet
    def init_db(self):
        # open database connection
        conn = self._connect()
        # create a cursor to execute sql commands
        cur = conn.cursor()

        # create table for storing normalized job postings (url is unique to prevent duplicates)
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                company TEXT NOT NULL,
                location TEXT NOT NULL,
                work_mode TEXT NOT NULL,
                skills TEXT NOT NULL,
                url TEXT NOT NULL UNIQUE,
                source TEXT NOT NULL,
                scraped_at TEXT NOT NULL
            )
            """
        )

        # create table for storing user alert filters
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS saved_filters (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                keyword TEXT DEFAULT '',
                location TEXT DEFAULT '',
                work_mode TEXT DEFAULT ''
            )
            """
        )

        # save table changes and close connection
        conn.commit()
        conn.close()

    # read all existing job urls from the database so scrapers skip duplicates
    def get_existing_keys(self):
        # open database connection
        conn = self._connect()
        # select every url currently stored in the jobs table
        rows = conn.execute("SELECT url FROM jobs").fetchall()
        # close the connection
        conn.close()

        # build a set of lowercase urls for fast duplicate checking
        keys = set()
        for row in rows:
            keys.add(row["url"].strip().lower())
        # return the set of existing keys
        return keys

    # save a list of ScrapedJob objects into the database (ignoring duplicates)
    def save_jobs(self, jobs):
        # open database connection
        conn = self._connect()
        # create cursor
        cur = conn.cursor()
        # keep track of only the jobs that were actually newly inserted
        newly_saved = []

        # loop through each scraped job
        for job in jobs:
            # turn the skills list into a comma-separated string for sqlite
            skills_str = ", ".join(job.skills)
            # insert the job, or ignore if the url already exists in the table
            cur.execute(
                """
                INSERT OR IGNORE INTO jobs
                    (title, company, location, work_mode, skills, url, source, scraped_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    job.title,  # job title
                    job.company,  # company name
                    job.location,  # location
                    job.work_mode,  # Remote / Hybrid / On-site
                    skills_str,  # skills as comma-separated text
                    job.url,  # unique job url
                    job.source,  # source site name
                    job.scraped_at,  # scrape timestamp
                ),
            )
            # rowcount == 1 means this job was genuinely new and got inserted
            if cur.rowcount == 1:
                newly_saved.append(job)

        # commit all inserts and close the database
        conn.commit()
        conn.close()
        # return the list of newly saved jobs
        return newly_saved

    # load all stored jobs from the database as a list of dictionaries
    def load_all_jobs(self):
        # open database connection
        conn = self._connect()
        # get all jobs ordered from newest to oldest
        rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
        # close database connection
        conn.close()

        # convert each sqlite row into a plain dictionary with skills as a list
        jobs = []
        for row in rows:
            # split the comma-separated skills string back into a python list
            skills_list = []
            if row["skills"]:
                for s in row["skills"].split(","):
                    cleaned = s.strip()
                    if cleaned != "":
                        skills_list.append(cleaned)

            # build the job dictionary
            jobs.append({
                "id": row["id"],  # database id
                "title": row["title"],  # job title
                "company": row["company"],  # company name
                "location": row["location"],  # location
                "work_mode": row["work_mode"],  # Remote / Hybrid / On-site
                "skills": skills_list,  # list of skills
                "url": row["url"],  # job url
                "source": row["source"],  # website source
                "scraped_at": row["scraped_at"],  # timestamp
            })

        # return all loaded jobs
        return jobs

    # helper to load jobs from a csv file (useful if you want stats without a database)
    def load_jobs_from_csv(self, csv_path):
        # list where we store parsed job dictionaries
        jobs = []
        # open the csv file for reading
        with open(csv_path, "r", encoding="utf-8", newline="") as f:
            # read each row as a dictionary using the csv header names
            reader = csv.DictReader(f)
            for row in reader:
                # split the skills column back into a list
                skills_list = []
                raw_skills = row.get("skills", "")
                for s in raw_skills.split(","):
                    cleaned = s.strip()
                    if cleaned != "":
                        skills_list.append(cleaned)

                # add the job dictionary to our list
                jobs.append({
                    "title": row.get("title", ""),  # job title
                    "company": row.get("company", ""),  # company name
                    "location": row.get("location", ""),  # job location
                    "work_mode": row.get("work_mode", "Unknown"),  # work mode
                    "skills": skills_list,  # list of skills
                    "url": row.get("url", ""),  # job link
                    "source": row.get("source", ""),  # source site
                    "scraped_at": row.get("scraped_at", ""),  # timestamp
                })
        # return the jobs read from csv
        return jobs

    # save a user's alert filter in the local database
    def add_saved_filter(self, user_email, keyword="", location="", work_mode=""):
        # open database connection
        conn = self._connect()
        # insert the new filter row
        conn.execute(
            """
            INSERT INTO saved_filters (user_email, keyword, location, work_mode)
            VALUES (?, ?, ?, ?)
            """,
            (user_email.strip(), keyword.strip(), location.strip(), work_mode.strip()),
        )
        # save changes and close connection
        conn.commit()
        conn.close()

    # load all saved user alert filters from the database
    def load_saved_filters(self):
        # open database connection
        conn = self._connect()
        # fetch every saved filter row
        rows = conn.execute("SELECT * FROM saved_filters").fetchall()
        # close connection
        conn.close()

        # turn each sqlite row into a plain dictionary
        filters = []
        for row in rows:
            filters.append({
                "id": row["id"],  # filter id
                "user_email": row["user_email"],  # email address to notify
                "keyword": row["keyword"],  # technical keyword or skill
                "location": row["location"],  # location preference
                "work_mode": row["work_mode"],  # Remote / Hybrid / On-site
            })
        # return all saved filters
        return filters

    # run the full scraping -> save to db -> optional email alerts pipeline
    def run_scraping_pipeline(self, sources=None, email_service=None, dry_run_emails=False):
        # get urls already in the database so we do not scrape duplicates
        existing_keys = self.get_existing_keys()
        # run the scrapers from our scraping package
        scraped_jobs = scrape_all(sources=sources, existing_keys=existing_keys)
        # save only newly found jobs into sqlite
        new_jobs = self.save_jobs(scraped_jobs)
        # print how many new jobs were stored
        print(f"[aggregation] saved {len(new_jobs)} new jobs to {self.db_path}")

        # counter for how many alert emails get sent
        alerts_sent = 0
        # if an email service was provided and we have new jobs, check user alerts
        if email_service is not None and len(new_jobs) > 0:
            # load all saved user filters from sqlite
            saved_filters = self.load_saved_filters()
            # send emails for matching new jobs
            alerts_sent = email_service.process_alerts(
                new_jobs,
                saved_filters,
                dry_run=dry_run_emails,
            )

        # load total job count in the database
        all_jobs = self.load_all_jobs()
        # return a simple summary dictionary
        return {
            "scraped_count": len(scraped_jobs),  # how many jobs scrapers returned
            "new_jobs_saved": len(new_jobs),  # how many were inserted into db
            "total_jobs_in_db": len(all_jobs),  # total jobs now in db
            "alerts_sent": alerts_sent,  # how many alert emails were sent
        }
