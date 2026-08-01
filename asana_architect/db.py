from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from asana_architect.models import Base

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DATA_DIR / "asana_architect.db"

_engine = None
_SessionLocal = None


def get_database_url(db_path: Path | None = None) -> str:
    path = db_path or DEFAULT_DB_PATH
    return f"sqlite:///{path}"


def init_engine(db_path: Path | None = None):
    global _engine, _SessionLocal

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db_url = get_database_url(db_path)
    _engine = create_engine(db_url, future=True)
    _SessionLocal = sessionmaker(bind=_engine, autoflush=False, autocommit=False, future=True)
    return _engine


def get_engine():
    if _engine is None:
        init_engine()
    return _engine


def get_session_factory():
    if _SessionLocal is None:
        init_engine()
    return _SessionLocal


def init_db(db_path: Path | None = None) -> None:
    engine = init_engine(db_path)
    Base.metadata.create_all(bind=engine)


def get_session() -> Generator[Session, None, None]:
    session_factory = get_session_factory()
    session = session_factory()
    try:
        yield session
    finally:
        session.close()
