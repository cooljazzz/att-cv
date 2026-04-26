# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for Attendance Marker.
Bundles FastAPI + Uvicorn + face_recognition + SQLite into a standalone app.

Build command:
    pyinstaller att_cv.spec
"""

import os
from pathlib import Path

block_cipher = None

# Project root (where this .spec file lives)
PROJECT_ROOT = os.path.dirname(os.path.abspath(SPEC))

a = Analysis(
    [os.path.join(PROJECT_ROOT, 'launcher.py')],
    pathex=[PROJECT_ROOT],
    binaries=[],
    datas=[
        # Include the static frontend files
        (os.path.join(PROJECT_ROOT, 'static'), 'static'),
        # Include backend package
        (os.path.join(PROJECT_ROOT, 'backend'), 'backend'),
    ],
    hiddenimports=[
        # FastAPI and its dependencies
        'fastapi',
        'fastapi.responses',
        'fastapi.staticfiles',
        'fastapi.middleware',
        'fastapi.middleware.cors',
        'starlette',
        'starlette.responses',
        'starlette.staticfiles',
        'starlette.routing',
        'starlette.middleware',

        # Uvicorn and its server backends
        'uvicorn',
        'uvicorn.config',
        'uvicorn.main',
        'uvicorn.loops',
        'uvicorn.loops.auto',
        'uvicorn.loops.asyncio',
        'uvicorn.protocols',
        'uvicorn.protocols.http',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.http.h11_impl',
        'uvicorn.protocols.http.httptools_impl',
        'uvicorn.protocols.websockets',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.protocols.websockets.wsproto_impl',
        'uvicorn.lifespan',
        'uvicorn.lifespan.on',
        'uvicorn.lifespan.off',
        'uvicorn.logging',

        # HTTP parsing
        'h11',
        'httptools',
        'websockets',
        'wsproto',

        # SQLAlchemy
        'sqlalchemy',
        'sqlalchemy.orm',
        'sqlalchemy.ext.declarative',
        'sqlalchemy.dialects.sqlite',

        # face_recognition and dlib
        'face_recognition',
        'face_recognition.api',
        'face_recognition_models',
        'dlib',

        # Multipart form parsing
        'multipart',
        'python_multipart',

        # Other dependencies
        'numpy',
        'PIL',
        'PIL.Image',
        'PIL.ImageOps',
        'PIL.ImageDraw',
        'PIL.ImageFont',

        # Async support
        'anyio',
        'anyio._backends',
        'anyio._backends._asyncio',
        'sniffio',

        # Pydantic (required by FastAPI)
        'pydantic',
        'pydantic.deprecated',
        'pydantic.deprecated.decorator',
        'pydantic_core',
        'typing_extensions',
        'annotated_types',

        # Backend modules
        'backend',
        'backend.database',
        'backend.face_engine',
        'backend.main',

        # System tray (optional, gracefully handled if missing)
        'pystray',
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # Exclude unused heavy packages to reduce size
        'tkinter',
        'matplotlib',
        'scipy',
        'pandas',
        'IPython',
        'jupyter',
        'notebook',
        'pytest',
    ],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='AttendanceMarker',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,  # Show console window for status messages
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    # icon='app_icon.ico',  # Uncomment if you have an .ico file
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='AttendanceMarker',
)
