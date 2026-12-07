"""SQLAlchemy database engine and session management."""
from __future__ import annotations

from pathlib import Path
from typing import Generator
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


def _build_engine(url: str):
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    if url.startswith("sqlite:///") and ":memory:" not in url:
        db_file = Path(url[len("sqlite:///"):])
        db_file.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(url, connect_args=connect_args, future=True)


engine = _build_engine(settings.database_url)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False, class_=Session)


class Base(DeclarativeBase):
    pass


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from sqlalchemy import inspect, text
    from app.models import entities  # noqa: F401

    Base.metadata.create_all(bind=engine)

    # Lightweight additive column migration for existing local SQLite DBs across phases
    inspector = inspect(engine)
    if "startups" in inspector.get_table_names():
        existing_cols = {c["name"] for c in inspector.get_columns("startups")}
        migrations = [
            ("tech_stack", "JSON DEFAULT '[]'"),
            ("source_url", "VARCHAR(500) DEFAULT ''"),
            ("last_verified_at", "DATETIME"),
        ]
        with engine.begin() as conn:
            for col_name, col_def in migrations:
                if col_name not in existing_cols:
                    conn.execute(text(f"ALTER TABLE startups ADD COLUMN {col_name} {col_def}"))

    if "applications" in inspector.get_table_names():
        app_cols = {c["name"] for c in inspector.get_columns("applications")}
        app_migrations = [
            ("source_platform", "VARCHAR(80) DEFAULT 'CampusHire AI'"),
            ("application_url", "VARCHAR(1000)"),
            ("process_stage", "VARCHAR(80) DEFAULT 'Saved'"),
            ("next_action", "VARCHAR(255)"),
            ("history", "JSON DEFAULT '[]'"),
        ]
        with engine.begin() as conn:
            for col_name, col_def in app_migrations:
                if col_name not in app_cols:
                    conn.execute(text(f"ALTER TABLE applications ADD COLUMN {col_name} {col_def}"))

    if "students" in inspector.get_table_names():
        st_cols = {c["name"] for c in inspector.get_columns("students")}
        st_migrations = [
            ("password_hash", "VARCHAR(255)"),
            ("role", "VARCHAR(40) DEFAULT 'student'"),
            ("dpdp_consent_given", "BOOLEAN DEFAULT 0"),
            ("dpdp_consent_at", "DATETIME"),
        ]
        with engine.begin() as conn:
            for col_name, col_def in st_migrations:
                if col_name not in st_cols:
                    conn.execute(text(f"ALTER TABLE students ADD COLUMN {col_name} {col_def}"))
