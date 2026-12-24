# import os so we can read DATABASE_PATH from environment variables
import os
# import sqlite3 to query and update the local sqlite database
import sqlite3


# helper to split a comma-separated skills string into a clean python list
def _parse_skills(raw_skills):
    # if skills is already a list, just return it
    if isinstance(raw_skills, list):
        return raw_skills
    # create an empty list for the skills
    result = []
    # if we have a non-empty string, split it by commas
    if raw_skills:
        for part in str(raw_skills).split(","):
            cleaned = part.strip()
            if cleaned != "":
                result.append(cleaned)
    # return the list of skills
    return result


# helper to turn a sqlite job row into a normal dictionary
def _row_to_job(row):
    # build and return the job dictionary
    return {
        "id": row["id"],  # database id of the job
        "title": row["title"],  # job title
        "company": row["company"],  # company name
        "location": row["location"],  # location string
        "work_mode": row["work_mode"],  # Remote / Hybrid / On-site
        "skills": _parse_skills(row["skills"]),  # list of skills
        "url": row["url"],  # link to job posting
        "source": row["source"],  # website source name
        "scraped_at": row["scraped_at"],  # date and time scraped
    }


# helper to turn a sqlite saved_filters row into a normal dictionary
def _row_to_filter(row):
    # build and return the filter dictionary
    return {
        "id": row["id"],  # database id of the filter
        "user_email": row["user_email"],  # user who owns this filter
        "keyword": row["keyword"],  # technical keyword or skill
        "location": row["location"],  # location filter
        "work_mode": row["work_mode"],  # work mode filter
    }


# service class for multi-criteria job search and custom alert filter CRUD
class SearchService:
    # constructor sets the sqlite database path and ensures tables exist
    def __init__(self, db_path=None):
        # use the given path, or DATABASE_PATH env variable, or default jobpulse.db
        if db_path is not None:
            self.db_path = db_path
        else:
            self.db_path = os.environ.get("DATABASE_PATH", "jobpulse.db")
        # make sure the required tables exist
        self.init_db()

    # open a sqlite connection where rows can be accessed by column name
    def _connect(self):
        # connect to the sqlite database file
        conn = sqlite3.connect(self.db_path)
        # use sqlite3.Row so we can read columns like row["title"]
        conn.row_factory = sqlite3.Row
        # return the connection
        return conn

    # create jobs and saved_filters tables if they do not exist yet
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

        # make sure the saved_filters table exists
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

    # filter an already loaded list of job dicts by keywords, location, work mode, or source
    def filter_job_list(self, jobs, keywords="", location="", work_mode="", source=""):
        # split keywords string (e.g. "python, docker") into individual lowercase words
        keyword_list = []
        raw_keywords = str(keywords or "").replace(",", " ")
        for word in raw_keywords.split():
            cleaned = word.strip().lower()
            if cleaned != "":
                keyword_list.append(cleaned)

        # clean the location, work_mode, and source filter values
        loc_filter = str(location or "").strip().lower()
        mode_filter = str(work_mode or "").strip().lower()
        source_filter = str(source or "").strip().lower()

        # list that will hold all jobs matching every active criterion
        matches = []
        # check each job one by one
        for job in jobs:
            # read job fields in lowercase
            title = str(job.get("title", "")).lower()
            company = str(job.get("company", "")).lower()
            job_loc = str(job.get("location", "")).lower()
            job_mode = str(job.get("work_mode", "")).lower()
            job_source = str(job.get("source", "")).lower()
            skills_text = " ".join(_parse_skills(job.get("skills", []))).lower()

            # check that every requested keyword appears in title, skills, or company
            searchable = title + " " + skills_text + " " + company
            all_keywords_match = True
            for kw in keyword_list:
                if kw not in searchable:
                    all_keywords_match = False
                    break
            if not all_keywords_match:
                continue

            # check location substring match if location filter was provided
            if loc_filter != "" and loc_filter not in job_loc:
                continue

            # check exact work mode match if work_mode filter was provided
            if mode_filter != "" and mode_filter != job_mode:
                continue

            # check source match if source filter was provided
            if source_filter != "" and source_filter != job_source:
                continue

            # this job matched all criteria, so add it to the results
            matches.append(job)

        # return all matching jobs
        return matches

    # search stored job listings from sqlite using multiple criteria
    def search_jobs(self, keywords="", location="", work_mode="", source=""):
        # open database connection
        conn = self._connect()
        # load all stored jobs newest first
        rows = conn.execute("SELECT * FROM jobs ORDER BY id DESC").fetchall()
        # close database connection
        conn.close()

        # convert sqlite rows into job dictionaries
        all_jobs = []
        for row in rows:
            all_jobs.append(_row_to_job(row))

        # apply the multi-criteria filter and return matching jobs
        return self.filter_job_list(
            all_jobs,
            keywords=keywords,
            location=location,
            work_mode=work_mode,
            source=source,
        )

    # CREATE: save a new custom alert filter for a user
    def create_filter(self, user_email, keyword="", location="", work_mode=""):
        # clean the user email
        email = str(user_email).strip()
        # make sure an email was provided
        if email == "":
            raise ValueError("user_email cannot be empty")

        # open database connection and insert the new filter
        conn = self._connect()
        cur = conn.cursor()
        cur.execute(
            """
            INSERT INTO saved_filters (user_email, keyword, location, work_mode)
            VALUES (?, ?, ?, ?)
            """,
            (
                email,  # user email
                str(keyword or "").strip(),  # keyword preference
                str(location or "").strip(),  # location preference
                str(work_mode or "").strip(),  # work mode preference
            ),
        )
        # get the new id assigned by sqlite
        new_id = cur.lastrowid
        # commit and close connection
        conn.commit()
        conn.close()

        # return the newly created filter record
        return self.get_filter_by_id(new_id)

    # READ: get all saved filters (or only the ones belonging to one user)
    def get_filters(self, user_email=None):
        # open database connection
        conn = self._connect()
        # if a user email is given, fetch only that user's filters
        if user_email is not None:
            rows = conn.execute(
                "SELECT * FROM saved_filters WHERE user_email = ? ORDER BY id DESC",
                (str(user_email).strip(),),
            ).fetchall()
        else:
            # otherwise fetch all saved filters
            rows = conn.execute("SELECT * FROM saved_filters ORDER BY id DESC").fetchall()
        # close connection
        conn.close()

        # convert rows to plain dictionaries
        filters = []
        for row in rows:
            filters.append(_row_to_filter(row))
        # return the list of filters
        return filters

    # READ (one): get a single saved filter by its id
    def get_filter_by_id(self, filter_id):
        # open connection and query by id
        conn = self._connect()
        row = conn.execute(
            "SELECT * FROM saved_filters WHERE id = ?",
            (filter_id,),
        ).fetchone()
        # close connection
        conn.close()

        # return None if no filter was found
        if row is None:
            return None
        # return the filter as a dictionary
        return _row_to_filter(row)

    # UPDATE: change keyword, location, or work_mode on an existing saved filter
    def update_filter(self, filter_id, keyword=None, location=None, work_mode=None):
        # load the existing filter first
        existing = self.get_filter_by_id(filter_id)
        # return None if this filter does not exist
        if existing is None:
            return None

        # keep the old value for any field that was not passed
        new_keyword = existing["keyword"] if keyword is None else str(keyword).strip()
        new_location = existing["location"] if location is None else str(location).strip()
        new_work_mode = existing["work_mode"] if work_mode is None else str(work_mode).strip()

        # open connection and update the filter row
        conn = self._connect()
        conn.execute(
            """
            UPDATE saved_filters
            SET keyword = ?, location = ?, work_mode = ?
            WHERE id = ?
            """,
            (new_keyword, new_location, new_work_mode, filter_id),
        )
        # commit changes and close connection
        conn.commit()
        conn.close()

        # return the updated filter dictionary
        return self.get_filter_by_id(filter_id)

    # DELETE: remove a saved filter by its id
    def delete_filter(self, filter_id):
        # open connection and delete the row
        conn = self._connect()
        cur = conn.cursor()
        cur.execute("DELETE FROM saved_filters WHERE id = ?", (filter_id,))
        # check if a row was actually deleted
        deleted = cur.rowcount > 0
        # save changes and close connection
        conn.commit()
        conn.close()
        # return True if deleted, False if not found
        return deleted
