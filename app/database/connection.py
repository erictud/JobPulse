# import contextlib so callers can use `with db.session_scope() as session:`
from contextlib import contextmanager
# import os to resolve DATABASE_PATH from environment variables
import os
# import SQLAlchemy engine and session factory builders
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

# import our ORM Base metadata so tables can be created automatically
from app.database.models import Base


# cache of DatabaseManager instances keyed by absolute SQLite path
_MANAGER_CACHE = {}


# resolve which SQLite database file path should be used
def resolve_db_path(db_path=None):
    raw_path = db_path if db_path is not None else os.environ.get("DATABASE_PATH", "jobpulse.db")
    if raw_path == ":memory:":
        return ":memory:"
    return os.path.abspath(raw_path)


# manager class encapsulating SQLAlchemy engine, session factory, and schema creation
class DatabaseManager:
    def __init__(self, db_path=None):
        self.db_path = resolve_db_path(db_path)
        if self.db_path == ":memory:":
            sqlite_url = "sqlite:///:memory:"
        else:
            parent_dir = os.path.dirname(self.db_path)
            if parent_dir != "":
                os.makedirs(parent_dir, exist_ok=True)
            sqlite_url = f"sqlite:///{self.db_path}"

        # create SQLAlchemy engine configured for local multi-request SQLite access
        self.engine = create_engine(
            sqlite_url,
            connect_args={"check_same_thread": False},
            future=True,
        )

        # enable foreign key enforcement on every SQLite connection
        @event.listens_for(self.engine, "connect")
        def _enable_sqlite_fk(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        # create session factory
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
        # ensure all ORM tables exist
        self.init_models()

    # create any missing tables defined on Base.metadata
    def init_models(self):
        Base.metadata.create_all(bind=self.engine)

    # open a new SQLAlchemy session directly
    def create_session(self):
        return self.SessionLocal()

    # transactional context manager that commits on success and rolls back on error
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


# get or create a cached DatabaseManager for the requested SQLite file path
def get_database_manager(db_path=None):
    resolved = resolve_db_path(db_path)
    if resolved == ":memory:":
        return DatabaseManager(":memory:")
    if resolved not in _MANAGER_CACHE:
        _MANAGER_CACHE[resolved] = DatabaseManager(resolved)
    else:
        _MANAGER_CACHE[resolved].init_models()
    return _MANAGER_CACHE[resolved]
