# import datetime to generate consistent readable timestamps
from datetime import datetime
# import SQLAlchemy column types and constraints
from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


# helper function that returns the current timestamp string
def now_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


# helper function to split comma-separated skills into a clean list
def split_skills(raw_skills):
    if isinstance(raw_skills, list):
        return raw_skills
    items = []
    if raw_skills:
        for piece in str(raw_skills).split(","):
            cleaned = piece.strip()
            if cleaned != "":
                items.append(cleaned)
    return items


# base declarative class for all JobPulse ORM models
class Base(DeclarativeBase):
    pass


# ORM model for registered application users and administrators
class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    full_name: Mapped[str] = mapped_column(String(150), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(30), nullable=False, default="user")
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    email_alerts_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[str] = mapped_column(String(30), nullable=False, default=now_timestamp)
    updated_at: Mapped[str] = mapped_column(String(30), nullable=False, default=now_timestamp)

    # convert the ORM user into a safe dictionary without password_hash
    def to_dict(self):
        return {
            "id": self.id,
            "email": self.email,
            "full_name": self.full_name,
            "role": self.role,
            "is_active": bool(self.is_active),
            "email_alerts_enabled": bool(self.email_alerts_enabled),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ORM model for active web login sessions stored in SQLite
class UserSession(Base):
    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_token: Mapped[str] = mapped_column(String(128), unique=True, nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    created_at: Mapped[str] = mapped_column(String(30), nullable=False, default=now_timestamp)
    expires_at: Mapped[str] = mapped_column(String(30), nullable=False)


# ORM model for configurable job scraping sources managed in the Admin Panel
class ScrapingSource(Base):
    __tablename__ = "scraping_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String(150), nullable=False)
    target_url: Mapped[str] = mapped_column(String(500), nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_run_at: Mapped[str] = mapped_column(String(30), nullable=False, default="")
    last_jobs_found: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_runs: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    # convert source record to a plain dictionary for templates and services
    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "display_name": self.display_name,
            "target_url": self.target_url,
            "is_enabled": bool(self.is_enabled),
            "last_run_at": self.last_run_at,
            "last_jobs_found": self.last_jobs_found,
            "total_runs": self.total_runs,
        }


# ORM model mapped to the shared jobs table populated by AggregationService
class Job(Base):
    __tablename__ = "jobs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    company: Mapped[str] = mapped_column(Text, nullable=False)
    location: Mapped[str] = mapped_column(Text, nullable=False)
    work_mode: Mapped[str] = mapped_column(Text, nullable=False)
    skills: Mapped[str] = mapped_column(Text, nullable=False, default="")
    url: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    source: Mapped[str] = mapped_column(Text, nullable=False)
    scraped_at: Mapped[str] = mapped_column(Text, nullable=False, default=now_timestamp)

    # convert job row into dictionary matching SearchService and AggregationService
    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "company": self.company,
            "location": self.location,
            "work_mode": self.work_mode,
            "skills": split_skills(self.skills),
            "url": self.url,
            "source": self.source,
            "scraped_at": self.scraped_at,
        }


# ORM model mapped to the shared saved_filters table
class SavedFilter(Base):
    __tablename__ = "saved_filters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_email: Mapped[str] = mapped_column(Text, nullable=False)
    keyword: Mapped[str] = mapped_column(Text, nullable=False, default="")
    location: Mapped[str] = mapped_column(Text, nullable=False, default="")
    work_mode: Mapped[str] = mapped_column(Text, nullable=False, default="")

    def to_dict(self):
        return {
            "id": self.id,
            "user_email": self.user_email,
            "keyword": self.keyword,
            "location": self.location,
            "work_mode": self.work_mode,
        }


# ORM model mapped to the shared saved_jobs table
class SavedJob(Base):
    __tablename__ = "saved_jobs"
    __table_args__ = (UniqueConstraint("user_email", "job_id", name="uq_saved_jobs_user_job"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_email: Mapped[str] = mapped_column(Text, nullable=False)
    job_id: Mapped[int] = mapped_column(Integer, nullable=False)
    saved_at: Mapped[str] = mapped_column(Text, nullable=False, default=now_timestamp)

    def to_dict(self):
        return {
            "id": self.id,
            "user_email": self.user_email,
            "job_id": self.job_id,
            "saved_at": self.saved_at,
        }


# ORM model mapped to the shared applications table
class Application(Base):
    __tablename__ = "applications"
    __table_args__ = (UniqueConstraint("user_email", "job_id", name="uq_applications_user_job"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_email: Mapped[str] = mapped_column(Text, nullable=False)
    job_id: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="Saved")
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    created_at: Mapped[str] = mapped_column(Text, nullable=False, default=now_timestamp)
    updated_at: Mapped[str] = mapped_column(Text, nullable=False, default=now_timestamp)

    def to_dict(self):
        return {
            "id": self.id,
            "user_email": self.user_email,
            "job_id": self.job_id,
            "status": self.status,
            "notes": self.notes,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


# ORM model mapped to the shared application_history table
class ApplicationHistory(Base):
    __tablename__ = "application_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[int] = mapped_column(Integer, nullable=False)
    old_status: Mapped[str] = mapped_column(Text, nullable=False)
    new_status: Mapped[str] = mapped_column(Text, nullable=False)
    changed_at: Mapped[str] = mapped_column(Text, nullable=False, default=now_timestamp)

    def to_dict(self):
        return {
            "id": self.id,
            "application_id": self.application_id,
            "old_status": self.old_status,
            "new_status": self.new_status,
            "changed_at": self.changed_at,
        }
