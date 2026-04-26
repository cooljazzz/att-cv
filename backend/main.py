from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from backend.database import Attendance, ClassSession, Student, get_db, init_db, BASE_DIR
from backend.face_engine import (
    DEFAULT_CLASS_DURATION_MINUTES,
    DEFAULT_LATE_BUFFER_MINUTES,
    DEFAULT_TOLERANCE,
    LIVENESS_FRAME_COUNT,
    enroll_student_photo,
    get_class_timing,
    scan_attendance_sequence,
)


STATIC_DIR = BASE_DIR / "static"


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="Attendance Marker",
    version="1.0.0",
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


def _get_student_or_404(db: Session, student_id: int) -> Student:
    student = db.query(Student).filter(Student.id == student_id).first()
    if student is None:
        raise HTTPException(status_code=404, detail="Student not found.")
    return student


def _get_class_or_404(db: Session, class_id: int) -> ClassSession:
    class_session = db.query(ClassSession).filter(ClassSession.id == class_id).first()
    if class_session is None:
        raise HTTPException(status_code=404, detail="Class not found.")
    return class_session


def _serialize_datetime(value: datetime | None) -> str | None:
    if value is None:
        return None
    return f"{value.isoformat()}Z"


def _parse_client_datetime(value: str | None) -> datetime | None:
    if not value:
        return None

    try:
        parsed_value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail="Scheduled start must be a valid date and time.",
        ) from exc

    if parsed_value.tzinfo is None:
        return parsed_value

    return parsed_value.astimezone(timezone.utc).replace(tzinfo=None)


def _serialize_class(class_session: ClassSession) -> dict[str, object]:
    timing = get_class_timing(class_session)
    return {
        "id": class_session.id,
        "title": class_session.title,
        "subject": class_session.subject,
        "created_at": _serialize_datetime(class_session.created_at),
        "scheduled_start": _serialize_datetime(timing["scheduled_start"]),
        "scheduled_end": _serialize_datetime(timing["scheduled_end"]),
        "late_deadline": _serialize_datetime(timing["late_deadline"]),
        "duration_minutes": timing["duration_minutes"],
        "late_buffer_minutes": timing["late_buffer_minutes"],
        "attendance_count": len(class_session.attendances),
    }


def _serialize_attendance(
    record: Attendance,
    class_session: ClassSession,
) -> dict[str, object]:
    return {
        "student_id": record.student.id,
        "student_name": record.student.name,
        "roll_number": record.student.roll_number,
        "confidence": record.confidence,
        "entry_confidence": record.entry_confidence or record.confidence,
        "exit_confidence": record.exit_confidence,
        "marked_at": _serialize_datetime(record.marked_at),
        "entry_time": _serialize_datetime(record.entry_time or record.marked_at),
        "exit_time": _serialize_datetime(record.exit_time),
        "entry_status": record.entry_status or "on_time",
        "attendance_status": record.attendance_status or "entry_recorded",
        "class_id": class_session.id,
    }


@app.get("/")
def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/health")
def health(db: Session = Depends(get_db)) -> dict[str, int | str]:
    return {
        "status": "ok",
        "students": db.query(Student).count(),
        "classes": db.query(ClassSession).count(),
        "attendance_records": db.query(Attendance).count(),
    }


@app.get("/api/students")
def list_students(db: Session = Depends(get_db)) -> dict[str, list[dict[str, int | str]]]:
    students = db.query(Student).order_by(Student.name.asc()).all()
    return {
        "students": [
            {
                "id": student.id,
                "name": student.name,
                "roll_number": student.roll_number,
                "photo_count": len(student.photos),
            }
            for student in students
        ]
    }


@app.post("/api/students")
def create_student(
    name: str = Form(...),
    roll_number: str = Form(...),
    db: Session = Depends(get_db),
) -> dict[str, int | str]:
    cleaned_name = name.strip()
    cleaned_roll_number = roll_number.strip()

    if not cleaned_name:
        raise HTTPException(status_code=400, detail="Student name cannot be empty.")

    if not cleaned_roll_number:
        raise HTTPException(status_code=400, detail="Roll number cannot be empty.")

    existing_student = (
        db.query(Student).filter(Student.roll_number == cleaned_roll_number).first()
    )
    if existing_student:
        raise HTTPException(status_code=400, detail="Roll number already exists.")

    student = Student(
        name=cleaned_name,
        roll_number=cleaned_roll_number,
    )
    db.add(student)
    db.commit()
    db.refresh(student)

    return {
        "id": student.id,
        "name": student.name,
        "roll_number": student.roll_number,
        "message": "Student created successfully.",
    }


@app.post("/api/students/{student_id}/photos")
async def upload_student_photos(
    student_id: int,
    files: list[UploadFile] = File(...),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    student = _get_student_or_404(db, student_id)
    successful_uploads: list[dict[str, object]] = []
    failed_uploads: list[dict[str, str]] = []

    for upload in files:
        image_bytes = await upload.read()
        if not image_bytes:
            failed_uploads.append(
                {
                    "filename": upload.filename or "unknown-file",
                    "error": "The uploaded file was empty.",
                }
            )
            continue

        try:
            photo = enroll_student_photo(
                db,
                student=student,
                filename=upload.filename or "photo.jpg",
                image_bytes=image_bytes,
            )
            successful_uploads.append(
                {
                    "photo_id": photo.id,
                    "filename": upload.filename or "photo.jpg",
                    "stored_path": photo.file_path,
                }
            )
        except ValueError as exc:
            failed_uploads.append(
                {
                    "filename": upload.filename or "unknown-file",
                    "error": str(exc),
                }
            )

    if not successful_uploads:
        raise HTTPException(
            status_code=400,
            detail={
                "message": "No photo could be enrolled for this student.",
                "failed_files": failed_uploads,
            },
        )

    return {
        "message": "Photos processed.",
        "student_id": student.id,
        "successful_uploads": successful_uploads,
        "failed_uploads": failed_uploads,
    }


@app.get("/api/classes")
def list_classes(db: Session = Depends(get_db)) -> dict[str, list[dict[str, object]]]:
    classes = db.query(ClassSession).order_by(ClassSession.created_at.desc()).all()
    return {
        "classes": [_serialize_class(class_session) for class_session in classes]
    }


@app.post("/api/classes")
def create_class(
    title: str = Form(...),
    subject: str | None = Form(None),
    scheduled_start: str | None = Form(None),
    duration_minutes: int = Form(DEFAULT_CLASS_DURATION_MINUTES),
    late_buffer_minutes: int = Form(DEFAULT_LATE_BUFFER_MINUTES),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    cleaned_title = title.strip()
    cleaned_subject = subject.strip() if subject else None

    if not cleaned_title:
        raise HTTPException(status_code=400, detail="Class title cannot be empty.")

    if duration_minutes < 1 or duration_minutes > 720:
        raise HTTPException(
            status_code=400,
            detail="Class duration should be between 1 and 720 minutes.",
        )

    if late_buffer_minutes < 0 or late_buffer_minutes > duration_minutes:
        raise HTTPException(
            status_code=400,
            detail="Late buffer should be between 0 minutes and the class duration.",
        )

    parsed_start = _parse_client_datetime(scheduled_start) or datetime.utcnow()

    class_session = ClassSession(
        title=cleaned_title,
        subject=cleaned_subject,
        scheduled_start=parsed_start,
        duration_minutes=duration_minutes,
        late_buffer_minutes=late_buffer_minutes,
    )
    db.add(class_session)
    db.commit()
    db.refresh(class_session)
    return {**_serialize_class(class_session), "message": "Class created successfully."}


@app.post("/api/attendance/scan/{class_id}")
async def scan_attendance(
    class_id: int,
    mode: str = Form("entry"),
    frames: list[UploadFile] | None = File(None),
    image: UploadFile | None = File(None),
    tolerance: float = Form(DEFAULT_TOLERANCE),
    db: Session = Depends(get_db),
) -> dict[str, object]:
    class_session = _get_class_or_404(db, class_id)
    scan_mode = mode.strip().lower()
    uploads = list(frames or [])
    if image is not None:
        uploads.append(image)

    if scan_mode not in {"entry", "exit"}:
        raise HTTPException(status_code=400, detail="Scan mode must be entry or exit.")

    if not uploads:
        raise HTTPException(status_code=400, detail="No camera frames were uploaded.")

    if not 0.2 <= tolerance <= 0.8:
        raise HTTPException(
            status_code=400,
            detail="Tolerance should stay between 0.2 and 0.8.",
        )

    image_frames: list[bytes] = []
    for upload in uploads[: max(LIVENESS_FRAME_COUNT, len(uploads))]:
        frame_bytes = await upload.read()
        if frame_bytes:
            image_frames.append(frame_bytes)

    if not image_frames:
        raise HTTPException(status_code=400, detail="The uploaded camera frames were empty.")

    try:
        return scan_attendance_sequence(
            db,
            class_session=class_session,
            image_frames=image_frames,
            scan_mode=scan_mode,
            tolerance=tolerance,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/attendance/{class_id}")
def get_attendance(class_id: int, db: Session = Depends(get_db)) -> dict[str, object]:
    class_session = _get_class_or_404(db, class_id)
    records = (
        db.query(Attendance)
        .filter(Attendance.class_session_id == class_id)
        .order_by(Attendance.marked_at.asc())
        .all()
    )

    return {
        "class": _serialize_class(class_session),
        "attendance": [_serialize_attendance(record, class_session) for record in records],
    }
