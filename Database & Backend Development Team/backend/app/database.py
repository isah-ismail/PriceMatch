"""SQLAlchemy engine / session wiring.

The schema is owned by the database team (``../database/handover``). The ORM
models in ``models.py`` mirror it and never create tables in production; the
``DB_SCHEMA`` setting puts the ``pricematch`` schema on the connection's
search path. Tests create the tables from the models on SQLite or PostgreSQL.
"""

from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from .config import get_settings


class Base(DeclarativeBase):
    pass


def make_engine(url: str | None = None, echo: bool | None = None):
    settings = get_settings()
    url = url or settings.database_url
    kwargs: dict = {"echo": settings.sql_echo if echo is None else echo, "pool_pre_ping": True}
    if url.startswith("sqlite"):
        from sqlalchemy.pool import StaticPool

        kwargs.update(connect_args={"check_same_thread": False}, poolclass=StaticPool)
    elif settings.db_schema:
        kwargs["connect_args"] = {"options": f"-c search_path={settings.db_schema},public"}
    return create_engine(url, hide_parameters=True, **kwargs)


engine = make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency: one session per request."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
