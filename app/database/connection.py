from contextlib import contextmanager
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.database.models import Base

# Cache DatabaseManager instances per SQLite path to avoid recreating engines.
_MANAGER_CACHE = {}


def resolve_db_path(db_path=None):
    """Return an absolute SQLite file path (or ':memory:')."""
    raw_path = db_path if db_path is not None else os.environ.get("DATABASE_PATH", "jobpulse.db")
    if raw_path == ":memory:":
        return ":memory:"
    return os.path.abspath(raw_path)


class DatabaseManager:
    """Manages the SQLAlchemy engine, sessions, and table initialization."""

    def __init__(self, db_path=None):
        self.db_path = resolve_db_path(db_path)
        if self.db_path == ":memory:":
            sqlite_url = "sqlite:///:memory:"
        else:
            parent_dir = os.path.dirname(self.db_path)
            if parent_dir != "":
                os.makedirs(parent_dir, exist_ok=True)
            sqlite_url = f"sqlite:///{self.db_path}"

        # Allow the SQLite connection to be used across FastAPI request threads.
        self.engine = create_engine(
            sqlite_url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        @event.listens_for(self.engine, "connect")
        def _enable_sqlite_fk(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
        self.init_models()

    def init_models(self):
        Base.metadata.create_all(bind=self.engine)

    def create_session(self):
        return self.SessionLocal()

    @contextmanager
    def session_scope(self):
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()


def get_database_manager(db_path=None):
    """Get or create a cached DatabaseManager for the given SQLite path."""
    resolved = resolve_db_path(db_path)
    if resolved == ":memory:":
        return DatabaseManager(":memory:")
    if resolved not in _MANAGER_CACHE:
        _MANAGER_CACHE[resolved] = DatabaseManager(resolved)
    else:
        _MANAGER_CACHE[resolved].init_models()
    return _MANAGER_CACHE[resolved]
