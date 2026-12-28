from sqlalchemy import func, select, update

from app.database.connection import get_database_manager
from app.database.models import (
    Application,
    Job,
    SavedFilter,
    SavedJob,
    ScrapingSource,
    User,
    UserSession,
    now_timestamp,
)
from app.scraping.registry import SCRAPERS

SOURCE_DISPLAY_NAMES = {
    "python_org": "Python.org Jobs",
    "remoteok": "RemoteOK Dev Jobs",
    "weworkremotely": "We Work Remotely",
}


class UserRepository:
    """Data-access methods for user accounts."""

    def __init__(self, db_path=None):
        self.db = get_database_manager(db_path)

    def create_user(self, email, full_name, password_hash, role="user", email_alerts_enabled=True):
        clean_email = str(email).strip().lower()
        clean_name = str(full_name).strip()
        now = now_timestamp()
        with self.db.session_scope() as session:
            user = User(
                email=clean_email,
                full_name=clean_name,
                password_hash=password_hash,
                role=role,
                is_active=True,
                email_alerts_enabled=bool(email_alerts_enabled),
                created_at=now,
                updated_at=now,
            )
            session.add(user)
            session.flush()
            return user.to_dict()

    def get_model_by_id(self, user_id):
        with self.db.session_scope() as session:
            return session.get(User, int(user_id))

    def get_model_by_email(self, email):
        clean_email = str(email or "").strip().lower()
        with self.db.session_scope() as session:
            stmt = select(User).where(func.lower(User.email) == clean_email)
            return session.execute(stmt).scalar_one_or_none()

    def get_by_id(self, user_id):
        user = self.get_model_by_id(user_id)
        return user.to_dict() if user is not None else None

    def get_by_email(self, email):
        user = self.get_model_by_email(email)
        return user.to_dict() if user is not None else None

    def list_users(self):
        """Return all registered users ordered by id."""
        with self.db.session_scope() as session:
            rows = session.execute(select(User).order_by(User.id.asc())).scalars().all()
            return [u.to_dict() for u in rows]

    def count_users(self):
        with self.db.session_scope() as session:
            count = session.execute(select(func.count(User.id))).scalar_one()
            return int(count or 0)

    def update_profile(self, user_id, full_name=None, email=None, email_alerts_enabled=None):
        """Update profile fields and propagate email changes to related tables."""
        with self.db.session_scope() as session:
            user = session.get(User, int(user_id))
            if user is None:
                return None

            old_email = user.email
            if full_name is not None:
                user.full_name = str(full_name).strip()
            if email is not None:
                new_email = str(email).strip().lower()
                if new_email != old_email:
                    user.email = new_email
                    # Keep saved filters, bookmarks, and applications linked to the new email.
                    session.execute(
                        update(SavedFilter)
                        .where(func.lower(SavedFilter.user_email) == old_email.lower())
                        .values(user_email=new_email)
                    )
                    session.execute(
                        update(SavedJob)
                        .where(func.lower(SavedJob.user_email) == old_email.lower())
                        .values(user_email=new_email)
                    )
                    session.execute(
                        update(Application)
                        .where(func.lower(Application.user_email) == old_email.lower())
                        .values(user_email=new_email)
                    )
            if email_alerts_enabled is not None:
                user.email_alerts_enabled = bool(email_alerts_enabled)

            user.updated_at = now_timestamp()
            session.flush()
            return user.to_dict()

    def update_password(self, user_id, new_password_hash):
        with self.db.session_scope() as session:
            user = session.get(User, int(user_id))
            if user is None:
                return False
            user.password_hash = new_password_hash
            user.updated_at = now_timestamp()
            return True

    def set_role(self, user_id, role):
        if role not in ("user", "admin"):
            raise ValueError("Role must be 'user' or 'admin'")
        with self.db.session_scope() as session:
            user = session.get(User, int(user_id))
            if user is None:
                return None
            user.role = role
            user.updated_at = now_timestamp()
            session.flush()
            return user.to_dict()

    def set_active_status(self, user_id, is_active):
        with self.db.session_scope() as session:
            user = session.get(User, int(user_id))
            if user is None:
                return None
            user.is_active = bool(is_active)
            user.updated_at = now_timestamp()
            session.flush()
            return user.to_dict()


class SessionRepository:
    """Data-access methods for active login sessions."""

    def __init__(self, db_path=None):
        self.db = get_database_manager(db_path)

    def create_session(self, user_id, session_token, expires_at):
        with self.db.session_scope() as session:
            rec = UserSession(
                session_token=session_token,
                user_id=int(user_id),
                created_at=now_timestamp(),
                expires_at=expires_at,
            )
            session.add(rec)
            session.flush()
            return rec.session_token

    def get_user_by_token(self, session_token):
        """Return the user dict for a valid, non-expired session token."""
        if not session_token:
            return None
        now = now_timestamp()
        with self.db.session_scope() as session:
            stmt = select(UserSession).where(UserSession.session_token == session_token)
            sess = session.execute(stmt).scalar_one_or_none()
            if sess is None:
                return None
            if sess.expires_at < now:
                session.delete(sess)
                return None
            user = session.get(User, sess.user_id)
            if user is None or not user.is_active:
                return None
            return user.to_dict()

    def delete_session(self, session_token):
        if not session_token:
            return False
        with self.db.session_scope() as session:
            stmt = select(UserSession).where(UserSession.session_token == session_token)
            sess = session.execute(stmt).scalar_one_or_none()
            if sess is None:
                return False
            session.delete(sess)
            return True

    def delete_user_sessions(self, user_id):
        with self.db.session_scope() as session:
            stmt = select(UserSession).where(UserSession.user_id == int(user_id))
            rows = session.execute(stmt).scalars().all()
            for row in rows:
                session.delete(row)
            return len(rows)


class SourceRepository:
    """Data-access methods for configured scraping sources."""

    def __init__(self, db_path=None):
        self.db = get_database_manager(db_path)

    def seed_default_sources(self):
        """Insert any registered scrapers that are not yet stored in the database."""
        with self.db.session_scope() as session:
            for name, scraper_cls in SCRAPERS.items():
                existing = session.execute(
                    select(ScrapingSource).where(ScrapingSource.name == name)
                ).scalar_one_or_none()
                if existing is None:
                    scraper_instance = scraper_cls()
                    display_name = SOURCE_DISPLAY_NAMES.get(name, name.replace("_", " ").title())
                    session.add(
                        ScrapingSource(
                            name=name,
                            display_name=display_name,
                            target_url=scraper_instance.default_url,
                            is_enabled=True,
                            last_run_at="",
                            last_jobs_found=0,
                            total_runs=0,
                        )
                    )

    def list_sources(self):
        self.seed_default_sources()
        with self.db.session_scope() as session:
            rows = session.execute(select(ScrapingSource).order_by(ScrapingSource.id.asc())).scalars().all()
            return [row.to_dict() for row in rows]

    def get_by_id(self, source_id):
        self.seed_default_sources()
        with self.db.session_scope() as session:
            src = session.get(ScrapingSource, int(source_id))
            return src.to_dict() if src is not None else None

    def get_by_name(self, name):
        self.seed_default_sources()
        clean_name = str(name or "").strip().lower()
        with self.db.session_scope() as session:
            src = session.execute(
                select(ScrapingSource).where(ScrapingSource.name == clean_name)
            ).scalar_one_or_none()
            return src.to_dict() if src is not None else None

    def list_enabled_names(self):
        sources = self.list_sources()
        return [s["name"] for s in sources if s["is_enabled"]]

    def set_enabled(self, source_id, is_enabled):
        with self.db.session_scope() as session:
            src = session.get(ScrapingSource, int(source_id))
            if src is None:
                return None
            src.is_enabled = bool(is_enabled)
            session.flush()
            return src.to_dict()

    def record_scrape_run(self, source_name, jobs_found):
        clean_name = str(source_name or "").strip().lower()
        with self.db.session_scope() as session:
            src = session.execute(
                select(ScrapingSource).where(ScrapingSource.name == clean_name)
            ).scalar_one_or_none()
            if src is None:
                return None
            src.last_run_at = now_timestamp()
            src.last_jobs_found = int(jobs_found)
            src.total_runs = int(src.total_runs or 0) + 1
            session.flush()
            return src.to_dict()


class JobRepository:
    """Data-access methods for stored job postings."""

    def __init__(self, db_path=None):
        self.db = get_database_manager(db_path)

    def list_all(self):
        with self.db.session_scope() as session:
            rows = session.execute(select(Job).order_by(Job.id.desc())).scalars().all()
            return [row.to_dict() for row in rows]

    def get_by_id(self, job_id):
        with self.db.session_scope() as session:
            job = session.get(Job, int(job_id))
            return job.to_dict() if job is not None else None

    def count_jobs(self):
        with self.db.session_scope() as session:
            count = session.execute(select(func.count(Job.id))).scalar_one()
            return int(count or 0)

    def delete_job(self, job_id):
        with self.db.session_scope() as session:
            job = session.get(Job, int(job_id))
            if job is None:
                return False
            session.delete(job)
            return True


class ActivityRepository:
    """Aggregated counts and alert-eligible filter queries."""

    def __init__(self, db_path=None):
        self.db = get_database_manager(db_path)

    def count_saved_filters(self):
        with self.db.session_scope() as session:
            count = session.execute(select(func.count(SavedFilter.id))).scalar_one()
            return int(count or 0)

    def count_applications(self):
        with self.db.session_scope() as session:
            count = session.execute(select(func.count(Application.id))).scalar_one()
            return int(count or 0)

    def list_alert_eligible_filters(self):
        """Return saved filters excluding inactive users and users with alerts disabled."""
        with self.db.session_scope() as session:
            all_filters = session.execute(select(SavedFilter)).scalars().all()
            users = session.execute(select(User)).scalars().all()
            disabled_emails = {
                u.email.lower()
                for u in users
                if (not u.is_active) or (not u.email_alerts_enabled)
            }
            return [
                f.to_dict()
                for f in all_filters
                if f.user_email.strip().lower() not in disabled_emails
            ]
