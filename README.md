# Attendance Marker

A simple attendance system for a college project using:

- FastAPI for the backend API
- SQLite for local storage
- `face_recognition` for face encodings and face matching
- A plain HTML, CSS, and JavaScript frontend for the webcam flow

The idea is simple:

1. Add a student.
2. Upload 2 to 5 photos of that student.
3. Create a class session.
4. Open the webcam in the browser.
5. Capture frames and mark attendance automatically.

This version is intentionally kept small so it is easier to learn.

## Project Structure

```text
att-cv/
├── backend/
│   ├── database.py      # SQLite connection + SQLAlchemy models
│   ├── face_engine.py   # Face encoding, matching, and attendance marking
│   └── main.py          # FastAPI routes and static file serving
├── static/
│   ├── index.html       # Frontend page
│   ├── app.js           # Browser camera and API calls
│   └── style.css        # UI styling
├── data/
│   ├── db/              # SQLite database file is created here at runtime
│   └── photos/          # Uploaded student photos are stored here at runtime
├── requirements.txt
└── README.md
```

## Why This Version Is Simpler

The original idea used PostgreSQL and an OpenCV camera loop on the backend. For learning, that adds setup and extra complexity.

This project makes a few improvements:

- SQLite is used instead of PostgreSQL, so there is no separate database server to install.
- The browser camera is used instead of OpenCV webcam code, so the backend stays focused on face recognition.
- Multiple photos can be stored for one student, which improves matching compared to using only one image.
- Duplicate attendance is prevented with a unique database constraint.
- Enrollment rejects bad photos like images with no face or multiple faces.

## Installed Python Packages And Why They Are Needed

Install these packages from `requirements.txt`:

| Package | Why it is needed |
|---|---|
| `fastapi` | Builds the backend API and serves the frontend page. |
| `uvicorn[standard]` | Runs the FastAPI application locally. |
| `sqlalchemy` | Handles database tables and queries in Python. |
| `python-multipart` | Lets FastAPI accept form data and file uploads. |
| `face-recognition` | Creates 128-dimensional face encodings and compares faces. |
| `numpy` | Stores and processes face vectors. |
| `Pillow` | Reads uploaded images safely before face processing. |

## Important Note About `face-recognition`

`face-recognition` depends on `dlib`, and `dlib` can be the hardest part to install on some systems.

Recommended for easiest setup:

- Use Python 3.10 or 3.11 in a virtual environment.
- On Linux, make sure build tools like `cmake` and `build-essential` are available if `dlib` needs compilation.

If you are able to install `face-recognition` successfully, the rest of this project is straightforward.

## Setup

### 1. Create a virtual environment

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 2. Install packages

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Run the project

```bash
uvicorn backend.main:app --reload
```

Open this in your browser:

```text
http://127.0.0.1:8000
```

## How The Flow Works

### 1. Student enrollment

When you upload a student photo:

- the image is loaded with Pillow
- the face is detected
- one face encoding is created
- the photo is saved in `data/photos/`
- the face encoding is stored in SQLite

If the photo has no face, or more than one face, enrollment is rejected.

### 2. Attendance scan

When you scan from the webcam:

- the browser captures the current frame
- that frame is uploaded to the backend
- all faces in the frame are detected
- each detected face is compared against enrolled student samples
- if the best match is below the tolerance value, attendance is marked

### 3. Duplicate protection

Attendance is stored only once per student per class.

That means if the same student appears again in later scans, the app shows `already_marked` instead of creating duplicate rows.

## Database Tables

This project creates four tables:

- `students`
- `student_photos`
- `class_sessions`
- `attendance`

### `students`

Stores basic student information like name and roll number.

### `student_photos`

Stores:

- the path of each uploaded photo
- the face encoding extracted from that photo

### `class_sessions`

Stores the class name and subject for one attendance session.

### `attendance`

Stores:

- which student was matched
- which class session was active
- the confidence value
- the time attendance was marked

## API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| `GET` | `/` | Opens the frontend page |
| `GET` | `/api/health` | Simple project status |
| `GET` | `/api/students` | List students |
| `POST` | `/api/students` | Create a student |
| `POST` | `/api/students/{student_id}/photos` | Upload student photos |
| `GET` | `/api/classes` | List classes |
| `POST` | `/api/classes` | Create a class session |
| `POST` | `/api/attendance/scan/{class_id}` | Upload one webcam frame and mark attendance |
| `GET` | `/api/attendance/{class_id}` | View attendance for a class |

## Demo Usage

For your demo photos:

1. Open the app in the browser.
2. Add one student at a time.
3. Upload that student’s photos together.
4. If needed, use the `Add More Photos` form to improve one student’s samples.
5. Create a class session.
6. Start the camera.
7. Use `Scan Current Frame` or `Start Auto Scan`.

For better results:

- use clear front-facing photos
- use good lighting
- avoid blurred images
- try 2 to 5 photos per student from slightly different angles

## Matching Threshold

The frontend includes a `Match Tolerance` field.

- Lower value means stricter matching
- Higher value means easier matching

Start with:

- `0.48` for a balanced demo
- `0.42` if you want stricter matching
- `0.55` if faces are not being recognized easily

## Limitations

This is a good college demo, but not yet a production security system.

Current limitations:

- no liveness detection, so a printed photo could fool the system
- accuracy depends on lighting and camera quality
- `face_recognition` works well for demos, but larger deployments may need stronger models
- there is no authentication for teachers or admins

## Good Next Improvements

If you want to improve this later, add:

- teacher login
- subject-wise timetable
- export attendance to CSV
- liveness detection
- a stronger recognition model such as InsightFace

## Learning Notes

If you want to understand the code quickly, start in this order:

1. `backend/database.py`
2. `backend/face_engine.py`
3. `backend/main.py`
4. `static/app.js`

That path follows the same order as the real app flow.
