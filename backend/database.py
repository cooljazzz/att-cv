from __future__ import annotations

import os
from datetime import datetime
from pathlib import Path
from typing import Generator

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    create_engine,
    text,
)
from sqlalchemy.orm import Session, declarative_base, relationship, sessionmaker


import sys as _sys

def _get_base_dir() -> Path:
    """Get the application base directory (code root)."""
    env_val = os.environ.get("ATT_CV_BASE_DIR")
    if env_val:
        return Path(env_val)
    if getattr(_sys, "frozen", False):
        return Path(_sys._MEIPASS)
    return Path(__file__).resolve().parent.parent


def _get_data_dir() -> Path:
    """
    Get the persistent data directory for database and photos.
    In bundled mode this is next to the .exe so data survives across runs.
    """
    env_val = os.environ.get("ATT_CV_DATA_DIR")
    if env_val:
        return Path(env_val) / "data"
    if getattr(_sys, "frozen", False):
        return Path(_sys.executable).parent / "data"
    return Path(__file__).resolve().parent.parent / "data"


BASE_DIR = _get_base_dir()
DATA_DIR = _get_data_dir()
DB_DIR = DATA_DIR / "db"
PHOTOS_DIR = DATA_DIR / "photos"

DB_DIR.mkdir(parents=True, exist_ok=True)
PHOTOS_DIR.mkdir(parents=True, exist_ok=True)

DATABASE_URL = f"sqlite:///{(DB_DIR / 'attendance.db').as_posix()}"

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base = declarative_base()


class Student(Base):
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    roll_number = Column(String(50), nullable=False, unique=True, index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    photos = relationship(
        "StudentPhoto",
        back_populates="student",
        cascade="all, delete-orphan",
        order_by="StudentPhoto.created_at",
    )
    attendances = relationship("Attendance", back_populates="student")


class StudentPhoto(Base):
    __tablename__ = "student_photos"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    file_path = Column(String(300), nullable=False)
    face_encoding = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="photos")


class ClassSession(Base):
    __tablename__ = "class_sessions"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(120), nullable=False)
    subject = Column(String(120), nullable=True)
    scheduled_start = Column(DateTime, nullable=True)
    duration_minutes = Column(Integer, nullable=True, default=60)
    late_buffer_minutes = Column(Integer, nullable=True, default=10)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    attendances = relationship("Attendance", back_populates="class_session")


class Attendance(Base):
    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint(
            "student_id",
            "class_session_id",
            name="uq_attendance_student_class",
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    class_session_id = Column(
        Integer,
        ForeignKey("class_sessions.id"),
        nullable=False,
        index=True,
    )
    confidence = Column(Float, nullable=False)
    marked_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    entry_time = Column(DateTime, nullable=True)
    exit_time = Column(DateTime, nullable=True)
    entry_confidence = Column(Float, nullable=True)
    exit_confidence = Column(Float, nullable=True)
    entry_status = Column(String(30), nullable=True)
    attendance_status = Column(String(30), nullable=True)

    student = relationship("Student", back_populates="attendances")
    class_session = relationship("ClassSession", back_populates="attendances")


def _column_names(connection, table_name: str) -> set[str]:
    rows = connection.execute(text(f"PRAGMA table_info({table_name})")).fetchall()
    return {row[1] for row in rows}


def _ensure_column(
    connection,
    table_name: str,
    column_name: str,
    definition: str,
) -> None:
    if column_name in _column_names(connection, table_name):
        return

    connection.execute(
        text(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {definition}")
    )


def _run_migrations() -> None:
    with engine.begin() as connection:
        _ensure_column(connection, "class_sessions", "scheduled_start", "DATETIME")
        _ensure_column(
            connection,
            "class_sessions",
            "duration_minutes",
            "INTEGER DEFAULT 60",
        )
        _ensure_column(
            connection,
            "class_sessions",
            "late_buffer_minutes",
            "INTEGER DEFAULT 10",
        )

        _ensure_column(connection, "attendance", "entry_time", "DATETIME")
        _ensure_column(connection, "attendance", "exit_time", "DATETIME")
        _ensure_column(connection, "attendance", "entry_confidence", "FLOAT")
        _ensure_column(connection, "attendance", "exit_confidence", "FLOAT")
        _ensure_column(connection, "attendance", "entry_status", "VARCHAR(30)")
        _ensure_column(connection, "attendance", "attendance_status", "VARCHAR(30)")

        connection.execute(
            text(
                """
                UPDATE class_sessions
                SET scheduled_start = created_at
                WHERE scheduled_start IS NULL
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE class_sessions
                SET duration_minutes = 60
                WHERE duration_minutes IS NULL
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE class_sessions
                SET late_buffer_minutes = 10
                WHERE late_buffer_minutes IS NULL
                """
            )
        )

        connection.execute(
            text(
                """
                UPDATE attendance
                SET entry_time = marked_at
                WHERE entry_time IS NULL
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE attendance
                SET entry_confidence = confidence
                WHERE entry_confidence IS NULL
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE attendance
                SET entry_status = 'on_time'
                WHERE entry_status IS NULL
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE attendance
                SET attendance_status = 'completed'
                WHERE exit_time IS NOT NULL
                  AND attendance_status IS NULL
                """
            )
        )
        connection.execute(
            text(
                """
                UPDATE attendance
                SET attendance_status = 'entry_recorded'
                WHERE exit_time IS NULL
                  AND attendance_status IS NULL
                """
            )
        )


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
    _run_migrations()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
