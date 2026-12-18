"""Native Windows entry point, also used by the packaged HALO.exe."""
import ctypes
import hashlib
from ctypes import wintypes
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shutil
import subprocess
import sys
import threading
import webbrowser

from app_version import VERSION
from desktop_updates import UpdateManager, apply_update


LIFECYCLE = logging.getLogger("halo.desktop")
LIFECYCLE.setLevel(logging.INFO)
DESKTOP_PORT = 18765
APP_DIRECTORY = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Relay"
HELP_ORIGIN = "https://halo-ai-gateway.vercel.app"


BUNDLE = Path(__file__).parent
HALODIVE = (BUNDLE if getattr(sys, "frozen", False) else BUNDLE / "build") / "halodive" / "Halodive.exe"
HALODIVE_LOCK = threading.Lock()


def open_halodive():
    # Only the native picker can start the mic or request the full workspace.
    if not HALODIVE_LOCK.acquire(blocking=False):
        raise RuntimeError("Halodive is already open.")
    try:
        # The Windows workspace may outlive the one-file HALO process and its temporary directory.
        digest = hashlib.sha256(HALODIVE.read_bytes()).hexdigest()
        companion = APP_DIRECTORY / "Halodive" / digest / "Halodive.exe"
        if not companion.is_file() or hashlib.sha256(companion.read_bytes()).hexdigest() != digest:
            companion.parent.mkdir(parents=True, exist_ok=True)
            temporary = companion.with_suffix(".tmp")
            shutil.copyfile(HALODIVE, temporary)
            temporary.replace(companion)
        result = subprocess.run(
            [str(companion), "--halo"], cwd=companion.parent, timeout=180,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        )
        if result.returncode == 2:
            subprocess.Popen([str(companion)], cwd=companion.parent)
            return ""
        if result.returncode:
            raise OSError("Halodive could not start.")
        return result.stdout.decode("utf-8").strip()
    except subprocess.TimeoutExpired:
        raise RuntimeError("Halodive timed out. Open it again to retry.") from None
    finally:
        HALODIVE_LOCK.release()


def _high_contrast_enabled():
    class HighContrast(ctypes.Structure):
        _fields_ = [("size", ctypes.c_uint32), ("flags", ctypes.c_uint32), ("scheme", ctypes.c_void_p)]

    info = HighContrast(size=ctypes.sizeof(HighContrast))
    result = ctypes.windll.user32.SystemParametersInfoW(0x0042, info.size, ctypes.byref(info), 0)
    # If accessibility settings cannot be read, keep Windows in control.
    return not result or bool(info.flags & 1)


def sync_window_caption(window, theme):
    """Use Windows 11 per-window caption colors without changing system settings."""
    if sys.platform != "win32" or sys.getwindowsversion().build < 22000:
        return False
    try:
        native = window.native
        # Never cause WinForms to create a handle on the HTTP request thread.
        if native is None or native.IsDisposed or not native.IsHandleCreated:
            return False
        handle = native.Handle.ToInt64()
        if not handle:
            return False
        set_attribute = ctypes.windll.dwmapi.DwmSetWindowAttribute
        set_attribute.argtypes = [wintypes.HWND, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32]
        set_attribute.restype = ctypes.c_int32
        default = 0xFFFFFFFF
        colors = (default, default)
        if theme == "dark" and not _high_contrast_enabled():
            # COLORREF is 0x00BBGGRR; match web/dark-theme.css paper and ink.
            colors = (0x001B1C1C, 0x00F1F5F6)

        def apply(values):
            results = []
            for attribute, color in zip((35, 36), values):  # caption, caption text
                value = ctypes.c_uint32(color)
                results.append(set_attribute(handle, attribute, ctypes.byref(value), ctypes.sizeof(value)))
            return results == [0, 0]

        if apply(colors):
            return True
        if colors != (default, default):
            apply((default, default))
    except (AttributeError, OSError, RuntimeError, ValueError):
        # Keep the system title bar if the WebView handle or DWM is unavailable.
        pass
    return False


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


def watch_window(form, busy, updating):
    """Attach on the WinForms UI thread before the window is shown."""
    recovered = False

    def closing(sender, event):
        if event.Cancel:
            return
        reason = str(event.CloseReason)
        installing = updating()
        if reason in ("UserClosing", "TaskManagerClosing") and not installing and busy():
            # Default to keeping the window open. Never block Windows shutdown.
            ask = ctypes.windll.user32.MessageBoxW
            event.Cancel = ask(
                wintypes.HWND(sender.Handle.ToInt64()),
                "HALO is still working. Closing now may lose the result. Close anyway?",
                "HALO", 0x124,  # Yes/No, question, default No
            ) != 6
        LIFECYCLE.info("Close reason=%s update=%s cancelled=%s", reason, installing, event.Cancel)

    def failed(core, event):
        nonlocal recovered
        kind = str(event.ProcessFailedKind)
        LIFECYCLE.warning("WebView2 failure kind=%s", kind)
        if kind == "RenderProcessExited" and not recovered and not form.IsDisposed:
            recovered = True
            try:
                # Recover the page once. Never resubmit a model request or edit.
                core.Reload()
                LIFECYCLE.info("Reloaded after renderer exit")
            except Exception:
                LIFECYCLE.error("Could not reload WebView2 after renderer exit")

    def ready(control, event):
        if event.IsSuccess:
            control.CoreWebView2.ProcessFailed += failed
            LIFECYCLE.info("WebView2 ready")
        else:
            LIFECYCLE.error("WebView2 initialization failed")

    form.FormClosing += closing
    control = form.browser.webview
    if control.CoreWebView2 is None:
        control.CoreWebView2InitializationCompleted += ready
    else:
        control.CoreWebView2.ProcessFailed += failed
        LIFECYCLE.info("WebView2 ready")


def review_project_action(window, root, model, action, detail):
    """Modal WinForms review on the existing WebView UI thread. Closing defaults to deny."""
    from System import Action
    from System.Drawing import Size
    from System.Windows.Forms import (Button, DialogResult, DockStyle, FlowDirection, FlowLayoutPanel,
                                      Form, FormStartPosition, ScrollBars, TextBox)
    approved = False

    def show():
        nonlocal approved
        dialog = Form()
        try:
            dialog.Text = "HALO · Review project action"
            dialog.StartPosition = FormStartPosition.CenterParent
            dialog.ClientSize = Size(660, 435)
            dialog.MinimumSize = Size(420, 300)
            dialog.MinimizeBox = False
            controls = FlowLayoutPanel()
            controls.Dock = DockStyle.Bottom
            controls.FlowDirection = FlowDirection.RightToLeft
            controls.Height = 52
            allow, deny = Button(), Button()
            for button, label, result in ((allow, "Allow once", DialogResult.OK), (deny, "Deny", DialogResult.Cancel)):
                button.Text = label
                button.Size = Size(120, 40)
                button.DialogResult = result
                controls.Controls.Add(button)
            dialog.CancelButton = deny
            dialog.AcceptButton = deny
            review = TextBox()
            review.Multiline = review.ReadOnly = True
            review.ScrollBars = ScrollBars.Both
            review.Dock = DockStyle.Fill
            review.MaxLength = 0
            review.Text = (f"{action}\n\nFolder: {root}\nModel: {model}\n\n{detail}").replace("\r\n", "\n").replace("\n", "\r\n")
            review.Select(0, 0)
            dialog.Controls.Add(review)
            dialog.Controls.Add(controls)
            dialog.ActiveControl = deny
            approved = dialog.ShowDialog(window.native) == DialogResult.OK
        finally:
            dialog.Dispose()

    window.native.Invoke(Action(show))
    return approved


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
        window = user.FindWindowW(None, "HALO")
        if window:
            user.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
            user.SetForegroundWindow.argtypes = [ctypes.c_void_p]
            user.ShowWindow(window, 9)
            user.SetForegroundWindow(window)
        return None
    return handle


def prepare_help():
    """Keep help available in a browser even if WebView2 cannot start."""
    help_directory = APP_DIRECTORY / "Help"
    try:
        help_directory.mkdir(parents=True, exist_ok=True)
        web = Path(__file__).resolve().parent / "web"
        for name in ("guide.css", "guide.js", "home.css", "dark-theme.css", "theme.js", "theme-init.js",
                     "halo-brand.css", "halo-favicon.svg", "halo-logo.svg", "halo-wordmark.svg",
                     "minimal.css", "motion-polish.css", "scroll-reveal.js"):
            shutil.copyfile(web / name, help_directory / name)
        guide = (web / "guide.html").read_text(encoding="utf-8")
        # The persistent copy remains readable after the one-file bundle exits.
        # Its navigation should open the hosted app, rather than a file directory.
        for route in ("/", "/workbench", "/why-halo", "/account", "/admin"):
            guide = guide.replace(f'href="{route}"', f'href="{HELP_ORIGIN}{route}"')
        guide = guide.replace('href="/guide"', 'href="./guide.html"')
        (help_directory / "guide.html").write_text(guide, encoding="utf-8")
        return (help_directory / "guide.html").as_uri()
    except OSError:
        logging.exception("Could not prepare offline help")
        return f"{HELP_ORIGIN}/guide"


def offer_help(message, help_url):
    if ctypes.windll.user32.MessageBoxW(None, message + "\n\nOpen the setup guide?", "HALO", 0x24) == 6:
        webbrowser.open(help_url)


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
    if len(sys.argv) == 3 and sys.argv[1] == "--apply-update":
        configure_logging()
        apply_update(sys.argv[2])
        return
    configure_logging()
    instance = None
    server = None
    server_thread = None
    help_url = "https://relay-adaptive-runtime.vercel.app/guide"
    try:
        instance = acquire_instance()
        if instance is None:
            return
        help_url = prepare_help()
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Relay.Desktop")
        import webview
        from app import RUN_LOCK, create_server

        server = create_server(DESKTOP_PORT)
        server.desktop = True
        server.halodive = open_halodive if HALODIVE.is_file() else None
        server_thread = threading.Thread(
            target=server.serve_forever, name="HALO HTTP", daemon=True
        )
        server_thread.start()
        webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
        window = webview.create_window(
            "HALO",
            f"http://127.0.0.1:{DESKTOP_PORT}/",
            background_color="#fcfbf9",
            text_select=True,
            **window_geometry(),
        )
        import ram_engine
        root = Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent / "dist"
        ram_engine.engine = ram_engine.Engine(
            root / "engine", APP_DIRECTORY / "LocalEngine",
            lambda: window.create_file_dialog(webview.FileDialog.FOLDER),
            lambda: window.create_file_dialog(webview.FileDialog.OPEN, allow_multiple=False,
                                              file_types=("GGUF model (*.gguf)",)),
        )
        server.engine = ram_engine.engine
        server.pick_project = lambda: window.create_file_dialog(webview.FileDialog.FOLDER, allow_multiple=False)
        server.review_project = lambda *args: review_project_action(window, *args)
        server.desktop_appearance = lambda theme: sync_window_caption(window, theme)
        server.updater = UpdateManager(
            VERSION, sys.executable if getattr(sys, "frozen", False) else None,
            APP_DIRECTORY / "Updates", window.destroy,
        )

        def before_show():
            watch_window(window.native, RUN_LOCK.locked,
                         lambda: server.updater.snapshot()["state"] == "installing")

        window.events.before_show += before_show
        LIFECYCLE.info("Starting HALO %s pid=%s", VERSION, os.getpid())
        server.updater.check()
        webview.start(
            gui="edgechromium",
            private_mode=False,
            storage_path=str(APP_DIRECTORY / "WebView"),
        )
        LIFECYCLE.info("Window loop ended pid=%s", os.getpid())
    except OSError as exc:
        logging.exception("Desktop startup failed")
        if getattr(exc, "winerror", None) == 10048:
            offer_help(
                "HALO cannot start because port 18765 is already in use. "
                "Close the app using that port and try again.", help_url
            )
        else:
            offer_help("HALO could not start. Details are in " + str(APP_DIRECTORY / "desktop.log"), help_url)
    except Exception:
        logging.exception("Desktop startup failed")
        message = (
            "HALO could not open its window. Check that Microsoft Edge WebView2 "
            "is installed. The guide includes graphical and command-line setup "
            "and troubleshooting. Details are in " + str(APP_DIRECTORY / "desktop.log")
        )
        offer_help(message, help_url)
    finally:
        if server is not None:
            if server_thread is not None:
                server.shutdown()
                server_thread.join(timeout=3)
            server.server_close()
            if getattr(server, "engine", None):
                server.engine.close()
        if instance is not None:
            kernel = ctypes.WinDLL("kernel32")
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            kernel.CloseHandle(instance)


if __name__ == "__main__":
    main()
