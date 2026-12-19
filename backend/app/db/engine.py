"""Database engine and sessions. The only place that knows which database is used.

SQLite (a local file, default `backend/data/app.db`) in development; Postgres when deployed, chosen
by `DATABASE_URL` and served by the `psycopg[binary]` driver (docs/ASSUMPTIONS.md S1, D1).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool
from sqlmodel import Session, SQLModel, create_engine

from app.db import models  # noqa: F401  (registers the tables on SQLModel.metadata)

__all__ = ["Engine", "make_engine", "normalize_url", "init_db", "session_scope"]


def _is_memory(url: str) -> bool:
    return url in ("sqlite://", "sqlite:///:memory:") or "mode=memory" in url


def normalize_url(url: str) -> str:
    """Hosted Postgres (Neon, Render, Supabase) hands out `postgres://` or `postgresql://` URLs;
    SQLAlchemy reads those as the psycopg2 driver, but the installed driver is psycopg 3."""
    for prefix in ("postgres://", "postgresql://"):
        if url.startswith(prefix):
            return "postgresql+psycopg://" + url.removeprefix(prefix)
    return url


def make_engine(url: str) -> Engine:
    url = normalize_url(url)
    if not url.startswith("sqlite"):
        # pre_ping and recycle: hosted Postgres closes idle connections (Neon suspends when idle).
        return create_engine(url, pool_pre_ping=True, pool_recycle=300)

    kwargs: dict = {"connect_args": {"check_same_thread": False}}  # background tasks use threads
    if _is_memory(url):
        kwargs["poolclass"] = StaticPool  # one shared in-memory database
    else:
        Path(url.removeprefix("sqlite:///")).parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(url, **kwargs)

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - trivial
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        if not _is_memory(url):
            cur.execute("PRAGMA journal_mode=WAL")  # readers don't block the background writer
        cur.close()

    return engine


def init_db(engine: Engine) -> None:
    SQLModel.metadata.create_all(engine)


@contextmanager
def session_scope(engine: Engine) -> Iterator[Session]:
    """A session that commits on success and rolls back on error."""
    with Session(engine, expire_on_commit=False) as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
