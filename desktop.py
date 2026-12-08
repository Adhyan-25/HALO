"""Native Windows entry point, also used by the packaged Relay.exe."""
import ctypes
from ctypes import wintypes
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import sys
import threading
import webbrowser


DESKTOP_PORT = 18765
APP_DIRECTORY = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Relay"


def configure_logging():
    APP_DIRECTORY.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(
        APP_DIRECTORY / "desktop.log", maxBytes=500000, backupCount=2, encoding="utf-8"
    )
    logging.basicConfig(
        level=logging.WARNING,
        handlers=[handler],
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )


def acquire_instance():
    """Keep one desktop process so its browser profile cannot be opened twice."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    kernel.CreateMutexW.restype = ctypes.c_void_p
    handle = kernel.CreateMutexW(None, False, "Local\\Relay.Desktop")
    if not handle:
        raise ctypes.WinError(ctypes.get_last_error())
    if ctypes.get_last_error() == 183:
        kernel.CloseHandle.argtypes = [ctypes.c_void_p]
        kernel.CloseHandle(handle)
        user = ctypes.windll.user32
        user.FindWindowW.argtypes = [ctypes.c_wchar_p, ctypes.c_wchar_p]
        user.FindWindowW.restype = ctypes.c_void_p
        window = user.FindWindowW(None, "Relay")
        if window:
            user.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
            user.SetForegroundWindow.argtypes = [ctypes.c_void_p]
            user.ShowWindow(window, 9)
            user.SetForegroundWindow(window)
        return None
    return handle


def show_error(message):
    ctypes.windll.user32.MessageBoxW(None, message, "Relay", 0x10)


def window_geometry():
    """Fit the first window inside the usable desktop, including small displays."""
    area = wintypes.RECT()
    if not ctypes.windll.user32.SystemParametersInfoW(48, 0, ctypes.byref(area), 0):
        return {"width": 1000, "height": 640, "min_size": (700, 560)}
    available_width = area.right - area.left
    available_height = area.bottom - area.top
    width = min(1120, max(320, available_width - 48))
    height = min(820, max(320, available_height - 48))
    return {
        "width": width,
        "height": height,
        "x": area.left + (available_width - width) // 2,
        "y": area.top + (available_height - height) // 2,
        "min_size": (min(700, width), min(560, height)),
    }


def main():
    if sys.platform != "win32":
        raise RuntimeError("This launcher supports Windows. Use app.py on other platforms.")
    configure_logging()
    instance = None
    server = None
    server_thread = None
    try:
        instance = acquire_instance()
        if instance is None:
            return
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Relay.Desktop")
        import webview
        from app import create_server

        server = create_server(DESKTOP_PORT)
        server.desktop = True
        server_thread = threading.Thread(
            target=server.serve_forever, name="Relay HTTP", daemon=True
        )
        server_thread.start()
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        webview.create_window(
            "Relay",
            f"http://127.0.0.1:{DESKTOP_PORT}/workbench",
            background_color="#f0e8d6",
            text_select=True,
            **window_geometry(),
        )
        webview.start(
            gui="edgechromium",
            private_mode=False,
            storage_path=str(APP_DIRECTORY / "WebView"),
        )
    except OSError as exc:
        logging.exception("Desktop startup failed")
        if getattr(exc, "winerror", None) == 10048:
            show_error(
                "Relay cannot start because port 18765 is already in use. "
                "Close the app using that port and try again."
            )
        else:
            show_error("Relay could not start. Details are in " + str(APP_DIRECTORY / "desktop.log"))
    except Exception:
        logging.exception("Desktop startup failed")
        message = (
            "Relay could not open its window. It needs Microsoft Edge WebView2, "
            "which is included with Windows 11.\n\n"
            "Open Microsoft's WebView2 download page?"
        )
        if ctypes.windll.user32.MessageBoxW(None, message, "Relay", 0x24) == 6:
            webbrowser.open("https://developer.microsoft.com/microsoft-edge/webview2/")
    finally:
        if server is not None:
            if server_thread is not None:
                server.shutdown()
                server_thread.join(timeout=3)
            server.server_close()
        if instance is not None:
            kernel = ctypes.WinDLL("kernel32")
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel.CloseHandle(instance)


if __name__ == "__main__":
    main()
