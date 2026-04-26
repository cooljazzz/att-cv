"""
Attendance Marker — Desktop Launcher
Starts the FastAPI/Uvicorn server and opens the default browser.
Includes an optional system tray icon for clean shutdown.
"""

import os
import sys
import socket
import signal
import threading
import time
import webbrowser


def get_base_dir():
    """
    Get the application base directory.
    When running from a PyInstaller bundle, sys._MEIPASS points to the
    temporary directory where bundled files are extracted.
    In development, it's just the project root.
    """
    if getattr(sys, "frozen", False):
        return sys._MEIPASS
    return os.path.dirname(os.path.abspath(__file__))


def get_data_dir():
    """
    Get the persistent data directory for database and photos.
    In bundled mode, data is stored next to the .exe so it persists
    across runs (sys._MEIPASS is temporary and wiped each launch).
    """
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def find_free_port(start_port=8000, max_tries=100):
    """Find a free port starting from start_port."""
    for port in range(start_port, start_port + max_tries):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.bind(("127.0.0.1", port))
                return port
        except OSError:
            continue
    return start_port


def wait_for_server(host, port, timeout=30):
    """Wait until the Uvicorn server is responsive."""
    start = time.time()
    while time.time() - start < timeout:
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.settimeout(1)
                s.connect((host, port))
                return True
        except (ConnectionRefusedError, OSError):
            time.sleep(0.3)
    return False


def run_tray_icon(shutdown_event, port):
    """Run a system tray icon (requires pystray + Pillow)."""
    try:
        import pystray
        from PIL import Image, ImageDraw, ImageFont
    except ImportError:
        # pystray not available — just wait for shutdown signal
        print("  [Info] System tray not available (install pystray + Pillow).")
        print("  [Info] Close this window or press Ctrl+C to quit.\n")
        try:
            shutdown_event.wait()
        except KeyboardInterrupt:
            shutdown_event.set()
        return

    # Create a simple attendance-themed icon
    icon_size = 64
    img = Image.new("RGBA", (icon_size, icon_size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Blue circle background
    draw.ellipse([4, 4, 60, 60], fill=(37, 99, 235), outline=(59, 130, 246), width=2)
    # White checkmark
    draw.line([(18, 34), (28, 44), (46, 22)], fill="white", width=4)

    def on_open(icon, item):
        webbrowser.open(f"http://127.0.0.1:{port}")

    def on_quit(icon, item):
        icon.stop()
        shutdown_event.set()

    menu = pystray.Menu(
        pystray.MenuItem("Open in Browser", on_open, default=True),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Quit Attendance Marker", on_quit),
    )

    icon = pystray.Icon(
        "attendance_marker",
        img,
        "Attendance Marker",
        menu,
    )

    # Stop the icon when shutdown is triggered externally
    def watch_shutdown():
        shutdown_event.wait()
        icon.stop()

    watcher = threading.Thread(target=watch_shutdown, daemon=True)
    watcher.start()

    icon.run()


def main():
    """Main entry point for the desktop application."""
    print()
    print("=" * 60)
    print("  Attendance Marker — Desktop Application")
    print("=" * 60)

    host = "127.0.0.1"
    port = find_free_port(8000)

    # Set environment variables for the app modules to pick up
    base_dir = get_base_dir()
    data_dir = get_data_dir()

    os.environ["ATT_CV_BASE_DIR"] = base_dir
    os.environ["ATT_CV_DATA_DIR"] = data_dir
    os.environ["ATT_CV_HOST"] = host
    os.environ["ATT_CV_PORT"] = str(port)
    os.environ["ATT_CV_DESKTOP"] = "1"

    # Ensure the base dir is in the Python path so imports work
    if base_dir not in sys.path:
        sys.path.insert(0, base_dir)

    # Shutdown coordination
    shutdown_event = threading.Event()

    # Start Uvicorn in a background thread
    def run_server():
        try:
            import uvicorn
            uvicorn.run(
                "backend.main:app",
                host=host,
                port=port,
                log_level="warning",
                access_log=False,
            )
        except Exception as e:
            print(f"  [Error] Server error: {e}")
            shutdown_event.set()

    server_thread = threading.Thread(target=run_server, daemon=True)
    server_thread.start()

    print(f"  Server starting at http://{host}:{port}")
    print("  Waiting for server...")

    if wait_for_server(host, port):
        url = f"http://{host}:{port}"
        print(f"  Server is ready!")
        print(f"  Opening browser at {url}")
        print("=" * 60)

        # Where data is stored
        print(f"\n  Database & photos stored in: {data_dir}/data/")
        print("  (This data persists between sessions)\n")

        webbrowser.open(url)

        # Run the tray icon (blocking until quit)
        run_tray_icon(shutdown_event, port)
    else:
        print("  [Error] Server failed to start within 30 seconds.")
        shutdown_event.set()

    print("\n  Shutting down Attendance Marker...")
    print("  Goodbye!\n")
    os._exit(0)


if __name__ == "__main__":
    main()
