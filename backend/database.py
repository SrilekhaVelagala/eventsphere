import os
from sqlalchemy import create_engine, event
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

DB_DIR = os.path.dirname(os.path.abspath(__file__))


def get_current_db_path() -> str:
    db_env = os.getenv("EVENTSPHERE_DB")
    if db_env:
        return os.path.abspath(db_env)
    return os.path.join(DB_DIR, "eventsphere.db")


DB_PATH = get_current_db_path()
if os.path.dirname(DB_PATH):
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
DATABASE_URL = f"sqlite:///{DB_PATH}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False, "timeout": 30.0},
    pool_size=25,
    max_overflow=25,
)


@event.listens_for(engine, "connect")
def set_sqlite_pragma(dbapi_connection, connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA synchronous=NORMAL")
    cursor.execute("PRAGMA busy_timeout=30000")
    cursor.execute("PRAGMA cache_size=-64000")
    cursor.execute("PRAGMA temp_store=MEMORY")
    cursor.execute("PRAGMA wal_autocheckpoint=5000")
    cursor.close()


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def rebind_engine(new_path: str = None):
    """Rebinds the engine and SessionLocal if EVENTSPHERE_DB changes dynamically."""
    global DB_PATH, DATABASE_URL, engine, SessionLocal
    try:
        engine.dispose()
    except Exception:
        pass
    if new_path:
        DB_PATH = os.path.abspath(new_path)
    else:
        DB_PATH = get_current_db_path()
    if os.path.dirname(DB_PATH):
        os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    DATABASE_URL = f"sqlite:///{DB_PATH}"
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False, "timeout": 30.0},
        pool_size=25,
        max_overflow=25,
    )
    event.listen(engine, "connect", set_sqlite_pragma)
    SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    return engine


# Dependency to provide a database session per request
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
