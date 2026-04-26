# Building the Attendance Marker Windows Installer

This guide walks you through building the Attendance Marker as a standalone
Windows `.exe` application with a proper installer.

## Easiest Method: GitHub Actions (No Windows Machine Needed)

If your code is on GitHub, the `.exe` is built automatically in the cloud:

1. **Push your code to GitHub:**
   ```bash
   git add .
   git commit -m "Add Windows build configuration"
   git push origin main
   ```

2. **Go to the Actions tab** on your GitHub repository

3. **Wait for the build** to complete (~5-10 minutes)

4. **Download the artifacts:**
   - `AttendanceMarker-Windows-Portable` — ZIP with the standalone app
   - `AttendanceMarker-Windows-Installer` — Professional installer `.exe`

5. **For a tagged release** (creates a public download on GitHub):
   ```bash
   git tag v1.0.0
   git push origin v1.0.0
   ```

You can also **manually trigger** the build anytime from the GitHub Actions tab
by clicking "Run workflow".

---

## Alternative: Build Locally on Windows

## What You'll Get

- **AttendanceMarker.exe** — A standalone app that runs without Python installed
- **AttendanceMarker_Setup_v1.0.0.exe** — A Windows installer with Start Menu
  shortcuts, desktop icon, and uninstaller

## Prerequisites

### Required

1. **Windows 10/11 (64-bit)**
2. **Python 3.10 or 3.11** — [Download here](https://python.org/downloads/)
   - ✅ Check "Add Python to PATH" during installation
3. **Visual Studio Build Tools** (for compiling dlib)
   - [Download here](https://visualstudio.microsoft.com/visual-cpp-build-tools/)
   - Select "Desktop development with C++" workload
4. **CMake** — Install via pip: `pip install cmake`

### Optional (for creating an installer)

5. **Inno Setup 6** — [Download here](https://jrsoftware.org/isinfo.php)
   - Used to create a professional Windows installer
   - Without it, you'll still get a standalone `.exe` folder

## Quick Build (One Command)

Open a terminal in the project folder and run:

```cmd
build_windows.bat
```

This will:
1. Install build dependencies (PyInstaller, pystray)
2. Install project dependencies (FastAPI, face_recognition, etc.)
3. Build the standalone executable
4. Create the Windows installer (if Inno Setup is available)

## Manual Build Steps

If you prefer to build step by step:

### Step 1: Set Up Python Environment

```cmd
python -m venv venv
venv\Scripts\activate
pip install --upgrade pip
```

### Step 2: Install Dependencies

```cmd
pip install -r requirements.txt
pip install pyinstaller pystray pillow
```

> **Note about dlib:** If `face-recognition` fails to install, you may need to
> install dlib separately:
> ```cmd
> pip install cmake
> pip install dlib
> pip install face-recognition
> ```

### Step 3: Build with PyInstaller

```cmd
pyinstaller --clean --noconfirm att_cv.spec
```

This creates `dist\AttendanceMarker\` with the standalone application.

### Step 4: Test the Build

```cmd
dist\AttendanceMarker\AttendanceMarker.exe
```

The app should:
- Start the server
- Open your browser to `http://127.0.0.1:8000`
- Show a system tray icon (if pystray is available)

### Step 5: Create the Installer (Optional)

1. Install [Inno Setup](https://jrsoftware.org/isinfo.php)
2. Open `installer.iss` in Inno Setup
3. Click **Build > Compile**
4. Find the installer in `installer_output\`

Or from the command line (if Inno Setup is in PATH):

```cmd
iscc installer.iss
```

## Distribution

### Option A: Share the Installer (Recommended)

Send `installer_output\AttendanceMarker_Setup_v1.0.0.exe` to anyone.
They double-click it to install like any normal Windows application.

### Option B: Share as a Portable App

Zip the entire `dist\AttendanceMarker\` folder and share it.
Users extract it and run `AttendanceMarker.exe` directly.

## How It Works

When the user launches `AttendanceMarker.exe`:

1. A local web server starts (FastAPI + Uvicorn) on port 8000
2. The default browser opens to `http://127.0.0.1:8000`
3. A system tray icon appears (right-click to quit)
4. The SQLite database and student photos are stored in a `data\` folder
   next to the executable, so they persist between sessions

## Troubleshooting

| Problem | Solution |
|---|---|
| `dlib` won't install | Install Visual Studio Build Tools + CMake first |
| `face_recognition` import error | Make sure dlib installed successfully |
| App won't start | Check the console window for error messages |
| Browser doesn't open | Manually go to `http://127.0.0.1:8000` |
| Port 8000 in use | The app auto-finds a free port (check console) |
| Antivirus blocks it | Add an exception for `AttendanceMarker.exe` |

## File Overview

| File | Purpose |
|---|---|
| `launcher.py` | Desktop entry point — starts server + browser |
| `att_cv.spec` | PyInstaller build configuration |
| `installer.iss` | Inno Setup installer script |
| `build_windows.bat` | One-click build automation |
| `backend/` | FastAPI application code (unchanged) |
| `static/` | Frontend HTML/CSS/JS (unchanged) |
