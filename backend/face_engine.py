from __future__ import annotations

import json
import statistics
from datetime import datetime, timedelta
from io import BytesIO
from pathlib import Path
from typing import Any

import face_recognition
import numpy as np
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from backend.database import (
    BASE_DIR,
    PHOTOS_DIR,
    Attendance,
    ClassSession,
    Student,
    StudentPhoto,
)


DEFAULT_TOLERANCE = 0.48
MAX_IMAGE_SIZE = (1600, 1600)
DEFAULT_CLASS_DURATION_MINUTES = 60
DEFAULT_LATE_BUFFER_MINUTES = 10
LIVENESS_FRAME_COUNT = 4
MIN_LIVE_FRAMES = 3
MIN_RECOGNIZED_FRAMES = 3
MIN_FACE_AREA_RATIO = 0.02
MIN_EYE_CHANGE = 0.018
MIN_MOUTH_CHANGE = 0.02
MIN_POSE_CHANGE = 0.04


def _load_image_array(image_bytes: bytes) -> np.ndarray:
    try:
        with Image.open(BytesIO(image_bytes)) as image:
            image = ImageOps.exif_transpose(image).convert("RGB")
            image.thumbnail(MAX_IMAGE_SIZE)
            return np.array(image)
    except (OSError, ValueError) as exc:
        raise ValueError("The uploaded file is not a valid image.") from exc


def _face_box(location: tuple[int, int, int, int]) -> dict[str, int]:
    top, right, bottom, left = location
    return {
        "top": int(top),
        "right": int(right),
        "bottom": int(bottom),
        "left": int(left),
    }


def _encoding_to_json(encoding: np.ndarray) -> str:
    return json.dumps(encoding.tolist())


def _encoding_from_json(value: str) -> np.ndarray:
    return np.array(json.loads(value), dtype=np.float64)


def _point_distance(
    first: tuple[float, float],
    second: tuple[float, float],
) -> float:
    return float(((first[0] - second[0]) ** 2 + (first[1] - second[1]) ** 2) ** 0.5)


def _mean_point(points: list[tuple[int, int]]) -> tuple[float, float]:
    if not points:
        return (0.0, 0.0)

    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return (statistics.fmean(xs), statistics.fmean(ys))


def _box_width_height(location: tuple[int, int, int, int]) -> tuple[float, float]:
    top, right, bottom, left = location
    return (float(max(1, right - left)), float(max(1, bottom - top)))


def _eye_aspect_ratio(points: list[tuple[int, int]]) -> float:
    if len(points) < 6:
        return 0.0

    horizontal = _point_distance(points[0], points[3])
    if horizontal == 0:
        return 0.0

    return (
        _point_distance(points[1], points[5]) + _point_distance(points[2], points[4])
    ) / (2.0 * horizontal)


def _mouth_open_ratio(landmarks: dict[str, list[tuple[int, int]]]) -> float:
    top_lip = landmarks.get("top_lip") or []
    bottom_lip = landmarks.get("bottom_lip") or []

    if len(top_lip) < 7 or len(bottom_lip) < 7:
        return 0.0

    mouth_width = _point_distance(top_lip[0], top_lip[6])
    if mouth_width == 0:
        return 0.0

    top_center = _mean_point(top_lip[8:11] or top_lip)
    bottom_center = _mean_point(bottom_lip[8:11] or bottom_lip)
    return _point_distance(top_center, bottom_center) / mouth_width


def _landmark_metrics(
    landmarks: dict[str, list[tuple[int, int]]],
    location: tuple[int, int, int, int],
) -> dict[str, float]:
    top, right, bottom, left = location
    face_width = float(max(1, right - left))
    face_height = float(max(1, bottom - top))

    left_eye = landmarks.get("left_eye") or []
    right_eye = landmarks.get("right_eye") or []
    nose_tip = landmarks.get("nose_tip") or []

    left_eye_center = _mean_point(left_eye)
    right_eye_center = _mean_point(right_eye)
    nose_center = _mean_point(nose_tip)

    eye_mid_x = (left_eye_center[0] + right_eye_center[0]) / 2.0
    eye_mid_y = (left_eye_center[1] + right_eye_center[1]) / 2.0

    return {
        "eye_openness": (_eye_aspect_ratio(left_eye) + _eye_aspect_ratio(right_eye))
        / 2.0,
        "mouth_openness": _mouth_open_ratio(landmarks),
        "yaw": (nose_center[0] - eye_mid_x) / face_width,
        "pitch": (nose_center[1] - eye_mid_y) / face_height,
    }


def get_class_timing(class_session: ClassSession) -> dict[str, datetime | int]:
    scheduled_start = class_session.scheduled_start or class_session.created_at
    duration_minutes = (
        class_session.duration_minutes
        if class_session.duration_minutes is not None
        else DEFAULT_CLASS_DURATION_MINUTES
    )
    late_buffer_minutes = (
        class_session.late_buffer_minutes
        if class_session.late_buffer_minutes is not None
        else DEFAULT_LATE_BUFFER_MINUTES
    )

    return {
        "scheduled_start": scheduled_start,
        "scheduled_end": scheduled_start + timedelta(minutes=duration_minutes),
        "late_deadline": scheduled_start + timedelta(minutes=late_buffer_minutes),
        "duration_minutes": duration_minutes,
        "late_buffer_minutes": late_buffer_minutes,
    }


def extract_single_face_encoding(image_bytes: bytes) -> np.ndarray:
    image_array = _load_image_array(image_bytes)
    locations = face_recognition.face_locations(image_array, model="hog")

    if not locations:
        raise ValueError("No face found in the uploaded photo.")

    if len(locations) > 1:
        raise ValueError("Please upload a photo with only one clear face.")

    encodings = face_recognition.face_encodings(
        image_array,
        known_face_locations=locations,
    )

    if not encodings:
        raise ValueError("A face was detected, but the encoding could not be created.")

    return encodings[0]


def enroll_student_photo(
    db: Session,
    student: Student,
    filename: str,
    image_bytes: bytes,
) -> StudentPhoto:
    encoding = extract_single_face_encoding(image_bytes)

    student_dir = PHOTOS_DIR / f"student_{student.id}"
    student_dir.mkdir(parents=True, exist_ok=True)

    original_name = Path(filename).name or "photo.jpg"
    safe_name = original_name.replace(" ", "_")
    timestamp = datetime.utcnow().strftime("%Y%m%d%H%M%S%f")
    stored_path = student_dir / f"{student.roll_number}_{timestamp}_{safe_name}"
    stored_path.write_bytes(image_bytes)

    photo = StudentPhoto(
        student_id=student.id,
        file_path=str(stored_path.relative_to(BASE_DIR)),
        face_encoding=_encoding_to_json(encoding),
    )
    db.add(photo)
    db.commit()
    db.refresh(photo)
    return photo


def _load_known_samples(db: Session) -> list[dict[str, Any]]:
    samples: list[dict[str, Any]] = []
    photos = db.query(StudentPhoto).join(Student).all()

    for photo in photos:
        samples.append(
            {
                "student_id": photo.student.id,
                "student_name": photo.student.name,
                "roll_number": photo.student.roll_number,
                "encoding": _encoding_from_json(photo.face_encoding),
            }
        )

    return samples


def _best_match_for_face(
    face_encoding: np.ndarray,
    known_samples: list[dict[str, Any]],
) -> dict[str, Any] | None:
    best_by_student: dict[int, dict[str, Any]] = {}

    for sample in known_samples:
        distance = float(
            face_recognition.face_distance([sample["encoding"]], face_encoding)[0]
        )
        current_best = best_by_student.get(sample["student_id"])

        if current_best is None or distance < current_best["distance"]:
            best_by_student[sample["student_id"]] = {
                "student_id": sample["student_id"],
                "student_name": sample["student_name"],
                "roll_number": sample["roll_number"],
                "distance": distance,
            }

    if not best_by_student:
        return None

    return min(best_by_student.values(), key=lambda item: item["distance"])


def _analyze_frame(image_bytes: bytes) -> dict[str, Any] | None:
    image_array = _load_image_array(image_bytes)
    face_locations = face_recognition.face_locations(image_array, model="hog")

    if len(face_locations) > 1:
        raise ValueError("Show only one student to the camera while scanning.")

    if not face_locations:
        return None

    face_encodings = face_recognition.face_encodings(
        image_array,
        known_face_locations=face_locations,
    )
    face_landmarks = face_recognition.face_landmarks(image_array, face_locations)

    if not face_encodings:
        return None

    location = face_locations[0]
    width, height = _box_width_height(location)
    image_height, image_width = image_array.shape[:2]
    landmarks = face_landmarks[0] if face_landmarks else {}

    return {
        "encoding": face_encodings[0],
        "face_box": _face_box(location),
        "location": location,
        "area_ratio": (width * height) / float(max(1, image_width * image_height)),
        "metrics": _landmark_metrics(landmarks, location),
    }


def _select_consistent_match(
    observations: list[dict[str, Any]],
    known_samples: list[dict[str, Any]],
    tolerance: float,
) -> dict[str, Any] | None:
    matches_by_student: dict[int, list[dict[str, Any]]] = {}

    for observation in observations:
        best_match = _best_match_for_face(observation["encoding"], known_samples)
        if best_match is None or best_match["distance"] > tolerance:
            continue

        matches_by_student.setdefault(best_match["student_id"], []).append(
            {
                **observation,
                **best_match,
            }
        )

    if not matches_by_student:
        return None

    ranked_matches = sorted(
        matches_by_student.values(),
        key=lambda group: (
            len(group),
            -statistics.fmean(item["distance"] for item in group),
        ),
        reverse=True,
    )
    dominant_match = ranked_matches[0]

    if len(dominant_match) < MIN_RECOGNIZED_FRAMES:
        return None

    if len(ranked_matches) > 1 and len(ranked_matches[1]) == len(dominant_match):
        return None

    best_distance = min(item["distance"] for item in dominant_match)
    return {
        "student_id": dominant_match[0]["student_id"],
        "student_name": dominant_match[0]["student_name"],
        "roll_number": dominant_match[0]["roll_number"],
        "distance": round(best_distance, 4),
        "confidence": round(max(0.0, 1.0 - best_distance), 4),
        "face_box": dominant_match[-1]["face_box"],
        "observations": dominant_match,
    }


def _evaluate_liveness(observations: list[dict[str, Any]]) -> dict[str, Any]:
    if len(observations) < MIN_LIVE_FRAMES:
        return {
            "passed": False,
            "reason": "Keep one face in view for the whole scan and try again.",
        }

    average_face_area = statistics.fmean(item["area_ratio"] for item in observations)
    if average_face_area < MIN_FACE_AREA_RATIO:
        return {
            "passed": False,
            "reason": "Move a little closer to the camera for the live-face check.",
        }

    eye_values = [item["metrics"]["eye_openness"] for item in observations]
    mouth_values = [item["metrics"]["mouth_openness"] for item in observations]
    yaw_values = [item["metrics"]["yaw"] for item in observations]
    pitch_values = [item["metrics"]["pitch"] for item in observations]

    eye_change = max(eye_values) - min(eye_values)
    mouth_change = max(mouth_values) - min(mouth_values)
    pose_change = (max(yaw_values) - min(yaw_values)) + (
        max(pitch_values) - min(pitch_values)
    )

    if (
        eye_change >= MIN_EYE_CHANGE
        or mouth_change >= MIN_MOUTH_CHANGE
        or pose_change >= MIN_POSE_CHANGE
    ):
        return {
            "passed": True,
            "eye_change": round(eye_change, 4),
            "mouth_change": round(mouth_change, 4),
            "pose_change": round(pose_change, 4),
        }

    return {
        "passed": False,
        "reason": "Liveness check failed. Ask the student to blink or turn slightly.",
        "eye_change": round(eye_change, 4),
        "mouth_change": round(mouth_change, 4),
        "pose_change": round(pose_change, 4),
    }


def _attendance_payload(
    attendance: Attendance | None,
    class_session: ClassSession,
) -> dict[str, Any]:
    timing = get_class_timing(class_session)
    payload = {
        "scheduled_start": timing["scheduled_start"].isoformat(),
        "scheduled_end": timing["scheduled_end"].isoformat(),
        "late_deadline": timing["late_deadline"].isoformat(),
        "duration_minutes": timing["duration_minutes"],
        "late_buffer_minutes": timing["late_buffer_minutes"],
    }

    if attendance is None:
        return payload

    payload.update(
        {
            "entry_time": attendance.entry_time.isoformat()
            if attendance.entry_time
            else None,
            "exit_time": attendance.exit_time.isoformat() if attendance.exit_time else None,
            "entry_status": attendance.entry_status,
            "attendance_status": attendance.attendance_status,
            "entry_confidence": attendance.entry_confidence,
            "exit_confidence": attendance.exit_confidence,
        }
    )
    return payload


def mark_attendance_event(
    db: Session,
    student_id: int,
    class_session: ClassSession,
    confidence: float,
    scan_mode: str,
    detected_at: datetime | None = None,
) -> tuple[Attendance | None, str, str]:
    detected_at = detected_at or datetime.utcnow()
    timing = get_class_timing(class_session)
    attendance = (
        db.query(Attendance)
        .filter(
            Attendance.student_id == student_id,
            Attendance.class_session_id == class_session.id,
        )
        .first()
    )

    if scan_mode == "entry":
        if attendance is not None and attendance.entry_time is not None:
            return (
                attendance,
                "entry_already_marked",
                "Entry was already recorded from the front camera.",
            )

        if attendance is None:
            attendance = Attendance(
                student_id=student_id,
                class_session_id=class_session.id,
                confidence=confidence,
                marked_at=detected_at,
            )
            db.add(attendance)

        entry_status = "late" if detected_at > timing["late_deadline"] else "on_time"
        attendance.entry_time = detected_at
        attendance.entry_confidence = confidence
        attendance.entry_status = entry_status
        attendance.attendance_status = "entry_recorded"
        attendance.confidence = confidence
        attendance.marked_at = detected_at

        db.commit()
        db.refresh(attendance)

        if entry_status == "late":
            return (
                attendance,
                "entry_marked",
                "Entry recorded, but it was after the 10-minute grace window.",
            )

        return (
            attendance,
            "entry_marked",
            "Entry recorded within the allowed grace window.",
        )

    if scan_mode == "exit":
        if attendance is None or attendance.entry_time is None:
            return (
                None,
                "entry_missing",
                "Entry was not recorded yet. Use the front camera first.",
            )

        if attendance.exit_time is not None:
            return (
                attendance,
                "exit_already_marked",
                "Exit was already recorded from the rear camera.",
            )

        if detected_at < timing["scheduled_end"]:
            return (
                attendance,
                "exit_too_early",
                "Exit is blocked until the class hour ends.",
            )

        attendance.exit_time = detected_at
        attendance.exit_confidence = confidence
        attendance.attendance_status = "completed"
        attendance.confidence = max(attendance.confidence, confidence)

        db.commit()
        db.refresh(attendance)

        return (
            attendance,
            "exit_marked",
            "Exit recorded and attendance is now complete.",
        )

    raise ValueError("Unsupported scan mode.")


def scan_attendance_sequence(
    db: Session,
    class_session: ClassSession,
    image_frames: list[bytes],
    scan_mode: str,
    tolerance: float = DEFAULT_TOLERANCE,
) -> dict[str, Any]:
    known_samples = _load_known_samples(db)

    if not known_samples:
        raise ValueError("No student photos are enrolled yet.")

    if len(image_frames) < MIN_LIVE_FRAMES:
        raise ValueError(
            f"Capture at least {MIN_LIVE_FRAMES} live frames for scanning."
        )

    observations = [item for item in (_analyze_frame(frame) for frame in image_frames) if item]
    if len(observations) < MIN_LIVE_FRAMES:
        raise ValueError("Keep one face visible for a full second and try scanning again.")

    matched_student = _select_consistent_match(observations, known_samples, tolerance)
    schedule_payload = _attendance_payload(None, class_session)

    if matched_student is None:
        return {
            "class_id": class_session.id,
            "class_title": class_session.title,
            "scan_mode": scan_mode,
            "frames_processed": len(image_frames),
            "frames_with_face": len(observations),
            "detected_faces": 1,
            "recognized_count": 0,
            "unknown_count": 1,
            "schedule": schedule_payload,
            "results": [
                {
                    "status": "unknown",
                    "confidence": 0.0,
                    "distance": None,
                    "face_box": observations[-1]["face_box"],
                    "message": "No enrolled student matched this live face consistently.",
                    **schedule_payload,
                }
            ],
        }

    liveness = _evaluate_liveness(matched_student["observations"])
    if not liveness["passed"]:
        return {
            "class_id": class_session.id,
            "class_title": class_session.title,
            "scan_mode": scan_mode,
            "frames_processed": len(image_frames),
            "frames_with_face": len(observations),
            "detected_faces": 1,
            "recognized_count": 0,
            "unknown_count": 0,
            "schedule": schedule_payload,
            "results": [
                {
                    "status": "liveness_failed",
                    "student_id": matched_student["student_id"],
                    "student_name": matched_student["student_name"],
                    "roll_number": matched_student["roll_number"],
                    "distance": matched_student["distance"],
                    "confidence": matched_student["confidence"],
                    "face_box": matched_student["face_box"],
                    "message": liveness["reason"],
                    "liveness": liveness,
                    **schedule_payload,
                }
            ],
        }

    attendance, event_status, message = mark_attendance_event(
        db,
        student_id=matched_student["student_id"],
        class_session=class_session,
        confidence=matched_student["confidence"],
        scan_mode=scan_mode,
    )
    attendance_payload = _attendance_payload(attendance, class_session)

    return {
        "class_id": class_session.id,
        "class_title": class_session.title,
        "scan_mode": scan_mode,
        "frames_processed": len(image_frames),
        "frames_with_face": len(observations),
        "detected_faces": 1,
        "recognized_count": 1,
        "unknown_count": 0,
        "schedule": schedule_payload,
        "results": [
            {
                "status": event_status,
                "student_id": matched_student["student_id"],
                "student_name": matched_student["student_name"],
                "roll_number": matched_student["roll_number"],
                "distance": matched_student["distance"],
                "confidence": matched_student["confidence"],
                "face_box": matched_student["face_box"],
                "message": message,
                "liveness": liveness,
                **attendance_payload,
            }
        ],
    }
