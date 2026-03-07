from __future__ import annotations

import os
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


def get_database_url() -> str:
    return os.environ.get("DATABASE_URL", "sqlite+pysqlite:///./pve_service.db")


engine = create_engine(get_database_url(), pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


class Base(DeclarativeBase):
    pass


def reset_database(url: str | None = None) -> None:
    global engine, SessionLocal
    engine.dispose()
    engine = create_engine(url or get_database_url(), pool_pre_ping=True)
    SessionLocal.configure(bind=engine)


def init_db() -> None:
    from . import tables  # noqa: F401
    Base.metadata.create_all(bind=engine)
