# import datetime so we can record when an application status changes
from datetime import datetime
# import os to read DATABASE_PATH from environment variables
import os
# import sqlite3 to store simple status history records
import sqlite3

# import our query helpers and CRUD services
from app.services.query_processor import normalize_work_mode, parse_keywords
from app.services.search_service import SearchService
from app.services.tracker_service import VALID_STATUSES, TrackerService


# dictionary defining which status transitions make sense in an application lifecycle
ALLOWED_TRANSITIONS = {
    "Saved": ["Applied", "Rejected"],  # from Saved you can apply or mark rejected
    "Applied": ["Interview", "Offer", "Rejected", "Saved"],  # after applying you can get interview, offer, or rejected
    "Interview": ["Offer", "Rejected", "Applied"],  # after interview you can get an offer or rejection
    "Offer": ["Rejected", "Interview"],  # an offer can still be declined/rejected
    "Rejected": ["Saved", "Applied"],  # allow reopening a rejected application if user reapplies
}


# helper to return current timestamp string
def _now_str():
    # format timestamp as YYYY-MM-DD HH:MM:SS
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# business-logic service that manages the lifecycle of user applications and filter preferences
class ApplicationLifecycleService:
    # constructor creates or uses SearchService, TrackerService, and a history table
    def __init__(self, db_path=None):
        # decide which sqlite database file to use
        if db_path is not None:
            self.db_path = db_path
        else:
            self.db_path = os.environ.get("DATABASE_PATH", "jobpulse.db")
        # create the underlying search and tracker services on the same database
        self.search_service = SearchService(db_path=self.db_path)
        self.tracker_service = TrackerService(db_path=self.db_path)
        # make sure the application_history table exists
        self.init_db()

    # open a sqlite connection with dict-like row access
    def _connect(self):
        # connect to the sqlite database file
        conn = sqlite3.connect(self.db_path)
        # access columns by name
        conn.row_factory = sqlite3.Row
        # return connection
        return conn

    # create the application_history table to track status changes over time
    def init_db(self):
        # open connection
        conn = self._connect()
        # create table if it does not exist yet
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS application_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                application_id INTEGER NOT NULL,
                old_status TEXT NOT NULL,
                new_status TEXT NOT NULL,
                changed_at TEXT NOT NULL
            )
            """
        )
        # save changes and close connection
        conn.commit()
        conn.close()

    # save one status transition entry into application_history
    def _log_status_change(self, application_id, old_status, new_status):
        # open connection and insert the history row
        conn = self._connect()
        conn.execute(
            """
            INSERT INTO application_history (application_id, old_status, new_status, changed_at)
            VALUES (?, ?, ?, ?)
            """,
            (application_id, old_status, new_status, _now_str()),
        )
        # save and close connection
        conn.commit()
        conn.close()

    # ==================== APPLICATION LIFECYCLE ====================

    # save a job and start tracking it with status "Saved" in one step
    def save_and_track_job(self, user_email, job_id, notes=""):
        # bookmark the job in saved_jobs
        self.tracker_service.save_job(user_email, job_id)
        # check if the user is already tracking this job
        existing_apps = self.tracker_service.get_applications(user_email)
        for app_rec in existing_apps:
            if app_rec["job_id"] == job_id:
                return app_rec
        # otherwise create a new application record with status "Saved"
        new_app = self.tracker_service.create_application(
            user_email=user_email,
            job_id=job_id,
            status="Saved",
            notes=notes,
        )
        # log the initial creation in history
        self._log_status_change(new_app["id"], "None", "Saved")
        # return the new application record
        return new_app

    # mark a job as "Applied" (creates an application or promotes an existing "Saved" one)
    def apply_to_job(self, user_email, job_id, notes=""):
        # look for an existing application for this user and job
        existing_apps = self.tracker_service.get_applications(user_email)
        for app_rec in existing_apps:
            if app_rec["job_id"] == job_id:
                # if it is already Applied, just update notes if provided
                if app_rec["status"] == "Applied":
                    if notes != "":
                        return self.tracker_service.update_application(app_rec["id"], notes=notes)
                    return app_rec
                # otherwise move it to Applied through the lifecycle transition check
                return self.advance_status(app_rec["id"], "Applied", notes=notes if notes != "" else None)

        # if no application existed yet, create one directly with status "Applied"
        new_app = self.tracker_service.create_application(
            user_email=user_email,
            job_id=job_id,
            status="Applied",
            notes=notes,
        )
        # record initial status in history
        self._log_status_change(new_app["id"], "None", "Applied")
        # return the created application
        return new_app

    # move an existing application to a new status while checking allowed lifecycle transitions
    def advance_status(self, application_id, next_status, notes=None):
        # load the current application record
        current = self.tracker_service.get_application_by_id(application_id)
        # raise error if application does not exist
        if current is None:
            raise ValueError(f"Application {application_id} not found")

        # normalize the target status name using TrackerService validation
        target_status = self.tracker_service._validate_status(next_status)
        old_status = current["status"]

        # if the status did not change, only update notes if given
        if target_status == old_status:
            if notes is not None:
                return self.tracker_service.update_application(application_id, notes=notes)
            return current

        # check if moving from old_status to target_status is allowed
        allowed = ALLOWED_TRANSITIONS.get(old_status, [])
        if target_status not in allowed:
            raise ValueError(
                f"Cannot move application from '{old_status}' to '{target_status}'. "
                f"Allowed next statuses: {', '.join(allowed)}"
            )

        # update the application status (and notes if provided)
        updated = self.tracker_service.update_application(
            application_id,
            status=target_status,
            notes=notes,
        )
        # record the transition in application_history
        self._log_status_change(application_id, old_status, target_status)
        # return the updated application
        return updated

    # get the status change history for one application
    def get_application_history(self, application_id):
        # open connection and fetch history rows in chronological order
        conn = self._connect()
        rows = conn.execute(
            """
            SELECT id, application_id, old_status, new_status, changed_at
            FROM application_history
            WHERE application_id = ?
            ORDER BY id ASC
            """,
            (application_id,),
        ).fetchall()
        # close connection
        conn.close()

        # convert rows into simple dictionaries
        history = []
        for row in rows:
            history.append({
                "id": row["id"],  # history entry id
                "application_id": row["application_id"],  # related application id
                "old_status": row["old_status"],  # previous status
                "new_status": row["new_status"],  # new status
                "changed_at": row["changed_at"],  # timestamp of change
            })
        # return history list
        return history

    # return counts of a user's applications grouped by each lifecycle status
    def get_application_summary(self, user_email):
        # load all applications for this user
        apps = self.tracker_service.get_applications(user_email)
        # initialize every valid status count to 0
        summary = {"total": len(apps)}
        for status in VALID_STATUSES:
            summary[status] = 0
        # count how many applications are currently in each status
        for app_rec in apps:
            st = app_rec["status"]
            if st in summary:
                summary[st] = summary[st] + 1
        # return the summary dictionary
        return summary

    # ==================== FILTER PREFERENCES LIFECYCLE ====================

    # validate, normalize, deduplicate, and save a user's alert filter preference
    def save_filter_preference(self, user_email, keyword="", location="", work_mode=""):
        # normalize the three filter fields
        clean_keywords = ", ".join(parse_keywords(keyword))
        clean_location = str(location or "").strip()
        clean_mode = normalize_work_mode(work_mode)

        # do not allow saving a completely empty filter
        if clean_keywords == "" and clean_location == "" and clean_mode == "":
            raise ValueError("Please provide at least a keyword, location, or work mode.")

        # check if the user already has this exact same filter saved
        existing_filters = self.search_service.get_filters(user_email)
        for f in existing_filters:
            same_kw = f["keyword"].lower() == clean_keywords.lower()
            same_loc = f["location"].lower() == clean_location.lower()
            same_mode = f["work_mode"].lower() == clean_mode.lower()
            if same_kw and same_loc and same_mode:
                # return the existing filter instead of creating a duplicate
                return f

        # create and return the new filter preference
        return self.search_service.create_filter(
            user_email=user_email,
            keyword=clean_keywords,
            location=clean_location,
            work_mode=clean_mode,
        )

    # validate and update an existing filter preference
    def update_filter_preference(self, filter_id, keyword=None, location=None, work_mode=None):
        # load the existing filter so we can validate the final combined values
        existing = self.search_service.get_filter_by_id(filter_id)
        if existing is None:
            return None

        # normalize any newly provided fields
        new_kw = existing["keyword"] if keyword is None else ", ".join(parse_keywords(keyword))
        new_loc = existing["location"] if location is None else str(location).strip()
        new_mode = existing["work_mode"] if work_mode is None else normalize_work_mode(work_mode)

        # make sure the filter does not end up completely empty
        if new_kw == "" and new_loc == "" and new_mode == "":
            raise ValueError("Filter cannot have all criteria empty.")

        # save the normalized updates through SearchService
        return self.search_service.update_filter(
            filter_id,
            keyword=new_kw,
            location=new_loc,
            work_mode=new_mode,
        )

    # delete all saved filter preferences belonging to a user
    def clear_user_filters(self, user_email):
        # get all filters for this user
        filters = self.search_service.get_filters(user_email)
        # count how many we delete
        removed = 0
        for f in filters:
            if self.search_service.delete_filter(f["id"]):
                removed = removed + 1
        # return the number of deleted filters
        return removed
