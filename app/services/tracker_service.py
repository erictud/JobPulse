# import datetime to record when jobs are saved or applications updated
from datetime import datetime
# import os to read DATABASE_PATH from environment variables
import os
# import sqlite3 to manage saved_jobs and applications tables
import sqlite3


# list of allowed application statuses from the architecture document
VALID_STATUSES = ["Saved", "Applied", "Interview", "Offer", "Rejected"]


# helper to split a comma-separated skills string into a list
def _parse_skills(raw_skills):
    # create empty list
    result = []
    # split on commas if we have a non-empty string
    if raw_skills:
        for part in str(raw_skills).split(","):
            cleaned = part.strip()
            if cleaned != "":
                result.append(cleaned)
    # return the skills list
    return result


# helper to return the current date and time as a readable string
def _now_str():
    # format timestamp as YYYY-MM-DD HH:MM:SS
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# service class for full CRUD on saved jobs and job applications
class TrackerService:
    # constructor sets the sqlite database path and initializes tables
    def __init__(self, db_path=None):
        # use the given path, or DATABASE_PATH env variable, or default jobpulse.db
        if db_path is not None:
            self.db_path = db_path
        else:
            self.db_path = os.environ.get("DATABASE_PATH", "jobpulse.db")
        # make sure all needed tables exist
        self.init_db()

    # open a sqlite connection with dict-like row access
    def _connect(self):
        # connect to the sqlite database
        conn = sqlite3.connect(self.db_path)
        # allow accessing columns by name
        conn.row_factory = sqlite3.Row
        # return connection
        return conn

    # create jobs, saved_jobs, and applications tables if they do not exist yet
    def init_db(self):
        # open connection and cursor
        conn = self._connect()
        cur = conn.cursor()

        # make sure the jobs table exists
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

        # create table for jobs bookmarked/saved by a user
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS saved_jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                job_id INTEGER NOT NULL,
                saved_at TEXT NOT NULL,
                UNIQUE(user_email, job_id)
            )
            """
        )

        # create table for user application tracking records and statuses
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_email TEXT NOT NULL,
                job_id INTEGER NOT NULL,
                status TEXT NOT NULL,
                notes TEXT DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(user_email, job_id)
            )
            """
        )

        # save table changes and close connection
        conn.commit()
        conn.close()

    # helper to check if a job_id exists in the jobs table
    def _job_exists(self, conn, job_id):
        # query for a job with this id
        row = conn.execute("SELECT id FROM jobs WHERE id = ?", (job_id,)).fetchone()
        # return True if found, False otherwise
        return row is not None

    # helper to normalize and check that an application status is valid
    def _validate_status(self, status):
        # trim spaces from status
        cleaned = str(status or "").strip()
        # match against VALID_STATUSES ignoring letter case
        for valid in VALID_STATUSES:
            if cleaned.lower() == valid.lower():
                return valid
        # raise a clear error if status is not one of the allowed 5 values
        raise ValueError("Invalid status. Must be one of: " + ", ".join(VALID_STATUSES))

    # ==================== SAVED JOBS CRUD ====================

    # CREATE: save (bookmark) a job for a user
    def save_job(self, user_email, job_id):
        # clean the user email
        email = str(user_email).strip()
        if email == "":
            raise ValueError("user_email cannot be empty")

        # open connection
        conn = self._connect()
        # check that the job exists before saving it
        if not self._job_exists(conn, job_id):
            conn.close()
            raise ValueError(f"Job with id {job_id} does not exist")

        # insert into saved_jobs (ignore if this user already saved this job)
        now = _now_str()
        conn.execute(
            """
            INSERT OR IGNORE INTO saved_jobs (user_email, job_id, saved_at)
            VALUES (?, ?, ?)
            """,
            (email, job_id, now),
        )
        # commit and read back the saved record with job details
        conn.commit()
        row = conn.execute(
            """
            SELECT s.id AS saved_id, s.user_email, s.job_id, s.saved_at,
                   j.title, j.company, j.location, j.work_mode, j.skills, j.url, j.source
            FROM saved_jobs s
            JOIN jobs j ON s.job_id = j.id
            WHERE s.user_email = ? AND s.job_id = ?
            """,
            (email, job_id),
        ).fetchone()
        # close connection
        conn.close()

        # return the saved job record as a dictionary
        return {
            "saved_id": row["saved_id"],  # id in saved_jobs table
            "user_email": row["user_email"],  # user who saved it
            "job_id": row["job_id"],  # id of the job
            "saved_at": row["saved_at"],  # timestamp when saved
            "title": row["title"],  # job title
            "company": row["company"],  # company name
            "location": row["location"],  # job location
            "work_mode": row["work_mode"],  # Remote / Hybrid / On-site
            "skills": _parse_skills(row["skills"]),  # list of skills
            "url": row["url"],  # link to job posting
            "source": row["source"],  # scraping source
        }

    # READ: list all jobs saved by a user
    def get_saved_jobs(self, user_email):
        # open connection and join saved_jobs with jobs to get full details
        conn = self._connect()
        rows = conn.execute(
            """
            SELECT s.id AS saved_id, s.user_email, s.job_id, s.saved_at,
                   j.title, j.company, j.location, j.work_mode, j.skills, j.url, j.source
            FROM saved_jobs s
            JOIN jobs j ON s.job_id = j.id
            WHERE s.user_email = ?
            ORDER BY s.id DESC
            """,
            (str(user_email).strip(),),
        ).fetchall()
        # close connection
        conn.close()

        # convert rows into a list of dictionaries
        saved_list = []
        for row in rows:
            saved_list.append({
                "saved_id": row["saved_id"],  # saved record id
                "user_email": row["user_email"],  # user email
                "job_id": row["job_id"],  # job id
                "saved_at": row["saved_at"],  # when saved
                "title": row["title"],  # job title
                "company": row["company"],  # company name
                "location": row["location"],  # location
                "work_mode": row["work_mode"],  # work mode
                "skills": _parse_skills(row["skills"]),  # skills list
                "url": row["url"],  # job url
                "source": row["source"],  # source site
            })
        # return all saved jobs for this user
        return saved_list

    # DELETE: remove a job from a user's saved jobs list
    def remove_saved_job(self, user_email, job_id):
        # open connection and delete the matching row
        conn = self._connect()
        cur = conn.cursor()
        cur.execute(
            "DELETE FROM saved_jobs WHERE user_email = ? AND job_id = ?",
            (str(user_email).strip(), job_id),
        )
        # remember whether a row was actually deleted
        deleted = cur.rowcount > 0
        # save changes and close connection
        conn.commit()
        conn.close()
        # return True if removed, False otherwise
        return deleted

    # ==================== APPLICATION TRACKER CRUD ====================

    # helper to convert a joined application+job row into a plain dictionary
    def _row_to_application(self, row):
        # build and return the application dictionary
        return {
            "id": row["id"],  # application record id
            "user_email": row["user_email"],  # user email
            "job_id": row["job_id"],  # job id
            "status": row["status"],  # Saved / Applied / Interview / Offer / Rejected
            "notes": row["notes"],  # user's personal notes
            "created_at": row["created_at"],  # when created
            "updated_at": row["updated_at"],  # when last updated
            "title": row["title"],  # job title
            "company": row["company"],  # company name
            "location": row["location"],  # job location
            "work_mode": row["work_mode"],  # work mode
            "skills": _parse_skills(row["skills"]),  # list of skills
            "url": row["url"],  # job link
            "source": row["source"],  # source website
        }

    # CREATE: add a new application tracking record for a user and job
    def create_application(self, user_email, job_id, status="Saved", notes=""):
        # clean user email and check it is not empty
        email = str(user_email).strip()
        if email == "":
            raise ValueError("user_email cannot be empty")
        # make sure the status is one of the 5 allowed values
        valid_status = self._validate_status(status)

        # open connection
        conn = self._connect()
        # check that the job exists
        if not self._job_exists(conn, job_id):
            conn.close()
            raise ValueError(f"Job with id {job_id} does not exist")

        # check if an application already exists for this user and job
        existing = conn.execute(
            "SELECT id FROM applications WHERE user_email = ? AND job_id = ?",
            (email, job_id),
        ).fetchone()
        if existing is not None:
            conn.close()
            raise ValueError("Application already exists for this user and job")

        # insert the new application record
        now = _now_str()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO applications (user_email, job_id, status, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (email, job_id, valid_status, str(notes or "").strip(), now, now),
        )
        # get the new application id
        app_id = cur.lastrowid
        # commit and close connection
        conn.commit()
        conn.close()

        # return the full application dictionary with job details
        return self.get_application_by_id(app_id)

    # READ (all): list all applications for a user, optionally filtered by status
    def get_applications(self, user_email, status=None):
        # open connection
        conn = self._connect()
        # if a status filter was given, validate it and filter by status too
        if status is not None and str(status).strip() != "":
            valid_status = self._validate_status(status)
            rows = conn.execute(
                """
                SELECT a.*, j.title, j.company, j.location, j.work_mode, j.skills, j.url, j.source
                FROM applications a
                JOIN jobs j ON a.job_id = j.id
                WHERE a.user_email = ? AND a.status = ?
                ORDER BY a.updated_at DESC, a.id DESC
                """,
                (str(user_email).strip(), valid_status),
            ).fetchall()
        else:
            # otherwise return all applications for this user
            rows = conn.execute(
                """
                SELECT a.*, j.title, j.company, j.location, j.work_mode, j.skills, j.url, j.source
                FROM applications a
                JOIN jobs j ON a.job_id = j.id
                WHERE a.user_email = ?
                ORDER BY a.updated_at DESC, a.id DESC
                """,
                (str(user_email).strip(),),
            ).fetchall()
        # close connection
        conn.close()

        # convert all rows into plain dictionaries
        apps = []
        for row in rows:
            apps.append(self._row_to_application(row))
        # return the list of applications
        return apps

    # READ (one): get a single application record by its id
    def get_application_by_id(self, application_id):
        # open connection and join with jobs table
        conn = self._connect()
        row = conn.execute(
            """
            SELECT a.*, j.title, j.company, j.location, j.work_mode, j.skills, j.url, j.source
            FROM applications a
            JOIN jobs j ON a.job_id = j.id
            WHERE a.id = ?
            """,
            (application_id,),
        ).fetchone()
        # close connection
        conn.close()

        # return None if not found
        if row is None:
            return None
        # return the application dictionary
        return self._row_to_application(row)

    # UPDATE: update the status and/or notes of an existing application
    def update_application(self, application_id, status=None, notes=None):
        # fetch existing application record first
        existing = self.get_application_by_id(application_id)
        # return None if it does not exist
        if existing is None:
            return None

        # validate the new status if provided, otherwise keep the current status
        new_status = existing["status"] if status is None else self._validate_status(status)
        # use the new notes if provided, otherwise keep the current notes
        new_notes = existing["notes"] if notes is None else str(notes).strip()
        # record the update timestamp
        now = _now_str()

        # update the row in sqlite
        conn = self._connect()
        conn.execute(
            """
            UPDATE applications
            SET status = ?, notes = ?, updated_at = ?
            WHERE id = ?
            """,
            (new_status, new_notes, now, application_id),
        )
        # save changes and close connection
        conn.commit()
        conn.close()

        # return the updated application record
        return self.get_application_by_id(application_id)

    # DELETE: delete an application tracking record by its id
    def delete_application(self, application_id):
        # open connection and delete the row
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("DELETE FROM applications WHERE id = ?", (application_id,))
        # check if a row was actually removed
        deleted = cur.rowcount > 0
        # commit and close connection
        conn.commit()
        conn.close()
        # return True if deleted, False if not found
        return deleted
