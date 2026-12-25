# expose SQLAlchemy database connection helpers, ORM models, and repositories
from app.database.connection import DatabaseManager, get_database_manager, resolve_db_path
from app.database.models import (
    Application,
    ApplicationHistory,
    Base,
    Job,
    SavedFilter,
    SavedJob,
    ScrapingSource,
    User,
    UserSession,
)
from app.database.repositories import (
    ActivityRepository,
    JobRepository,
    SessionRepository,
    SourceRepository,
    UserRepository,
)
