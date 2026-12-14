"""User-triggered updates from HALO's stable public GitHub releases."""
import ctypes
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from urllib.parse import urlparse
from urllib.request import Request, urlopen
import uuid

REPOSITORY_ID = 1487439056
LATEST_URL = f"https://api.github.com/repositories/{REPOSITORY_ID}/releases/latest"
MAX_DOWNLOAD = 128 * 1024 * 1024


def version_tuple(value):
    match = re.fullmatch(r"(?:desktop-v)?(\d+)\.(\d+)\.(\d+)", value or "")
    if not match:
        raise ValueError("Unsupported release version.")
    return tuple(int(part) for part in match.groups())


def release_info(payload, current_version):
    if payload.get("draft") or payload.get("prerelease"):
        raise ValueError("A stable published release is required.")
    tag = payload.get("tag_name", "")
    latest = version_tuple(tag)
    page = urlparse(payload.get("html_url", ""))
    suffix = f"/releases/tag/{tag}"
    if (not tag.startswith("desktop-v") or page.scheme != "https" or page.netloc != "github.com"
            or not page.path.endswith(suffix) or page.query or page.fragment):
        raise ValueError("Unsupported GitHub release page.")
    repository_path = page.path[:-len(suffix)]
    if not re.fullmatch(r"/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repository_path):
        raise ValueError("Unsupported GitHub repository path.")
    asset = next((item for item in payload.get("assets", []) if item.get("name") == "HALO.exe"), {})
    url = asset.get("browser_download_url", "")
    parsed = urlparse(url)
    if (parsed.scheme != "https" or parsed.netloc != "github.com"
            or parsed.path != f"{repository_path}/releases/download/{tag}/HALO.exe"
            or parsed.query or parsed.fragment):
        raise ValueError("The release does not contain a trusted HALO executable.")
    digest = asset.get("digest") or ""
    if not re.fullmatch(r"sha256:[a-fA-F0-9]{64}", digest):
        raise ValueError("The release is missing its SHA-256 digest.")
    size = asset.get("size")
    if type(size) is not int or not 0 < size <= MAX_DOWNLOAD:
        raise ValueError("Unsupported update size.")
    return {"version": ".".join(map(str, latest)), "available": latest > version_tuple(current_version),
            "url": url, "sha256": digest[7:].lower(), "size": size}


def download_release(release, destination, progress=None):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    partial = destination.with_suffix(".part")
    digest, received = hashlib.sha256(), 0
    started = time.monotonic()
    request = Request(release["url"], headers={"User-Agent": "HALO-Desktop-Updater", "Accept": "application/octet-stream"})
    try:
        with urlopen(request, timeout=15) as response:
            final = urlparse(response.geturl())
            if final.scheme != "https" or final.netloc not in ("github.com", "release-assets.githubusercontent.com"):
                raise ValueError("The download was redirected to an untrusted address.")
            with partial.open("xb") as stream:
                while True:
                    chunk = response.read(64 * 1024)
                    if not chunk:
                        break
                    received += len(chunk)
                    if received > release["size"] or time.monotonic() - started > 300:
                        raise ValueError("The update download exceeded its expected size or time limit.")
                    digest.update(chunk)
                    stream.write(chunk)
                    if progress:
                        progress(min(99, round(received * 100 / release["size"])))
        if received != release["size"] or digest.hexdigest() != release["sha256"]:
            raise ValueError("The update download could not be verified. Please try again.")
        with partial.open("rb") as stream:
            if stream.read(2) != b"MZ":
                raise ValueError("The update is not a Windows executable.")
        os.replace(partial, destination)
    finally:
        partial.unlink(missing_ok=True)


def file_digest(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def install_staged(staged, target, backup, digest, attempts=90):
    """Replace atomically after the app exits, retrying its one-file parent lock."""
    staged, target, backup = map(Path, (staged, target, backup))
    if file_digest(staged) != digest:
        raise ValueError("The staged update failed verification.")
    with tempfile.NamedTemporaryFile(dir=target.parent, prefix=".halo-update-", suffix=".tmp", delete=False) as stream:
        temporary = Path(stream.name)
    try:
        shutil.copyfile(staged, temporary)
        if file_digest(temporary) != digest:
            raise ValueError("The replacement copy failed verification.")
        shutil.copy2(target, backup)
        for attempt in range(attempts):
            try:
                os.replace(temporary, target)
                return
            except PermissionError:
                if attempt == attempts - 1:
                    raise
                time.sleep(1)
    finally:
        temporary.unlink(missing_ok=True)


def wait_for_process(pid, cancelled=None):
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.OpenProcess.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_uint]
    kernel.OpenProcess.restype = ctypes.c_void_p
    kernel.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint]
    kernel.CloseHandle.argtypes = [ctypes.c_void_p]
    handle = kernel.OpenProcess(0x00100000, False, pid)
    if handle:
        try:
            deadline = time.monotonic() + 120
            while time.monotonic() < deadline:
                if cancelled and cancelled.exists():
                    return False
                result = kernel.WaitForSingleObject(handle, 500)
                if result == 0:
                    return True
                if result != 258:
                    raise OSError("Could not wait for HALO to close.")
            raise TimeoutError("HALO did not close in time to update.")
        finally:
            kernel.CloseHandle(handle)
    return True


def wait_for_helper(process, directory, timeout=300):
    # Windows can take over a minute to start the bundled one-file installer.
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise RuntimeError("The update helper could not start.")
        if (directory / "helper-ready").exists():
            return
        time.sleep(.1)
    raise TimeoutError("The update helper did not become ready.")


def restart_environment():
    # Each one-file process must outlive its parent and own its extraction folder.
    return dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")


def apply_update(config_path):
    config_path = Path(config_path).resolve()
    config = json.loads(config_path.read_text(encoding="utf-8"))
    target = Path(config["target"]).resolve()
    staged = config_path.parent / "HALO.exe"
    backup = config_path.parent / "previous.exe.bak"
    error_path = config_path.parent.parent / "last-error.txt"
    closed = replaced = False
    try:
        if target.suffix.lower() != ".exe" or target == staged or not target.is_file():
            raise ValueError("The update destination is invalid.")
        if file_digest(staged) != config["sha256"]:
            raise ValueError("The update helper could not verify its executable.")
        (config_path.parent / "helper-ready").write_text("ready", encoding="utf-8")
        cancelled = config_path.parent / "cancelled"
        if not wait_for_process(int(config["pid"]), cancelled) or cancelled.exists():
            return
        closed = True
        install_staged(staged, target, backup, config["sha256"])
        replaced = True
        subprocess.Popen([str(target)], cwd=str(target.parent), env=restart_environment())
    except Exception as exc:
        logging.exception("Desktop update could not be installed")
        error_path.write_text("Update could not be installed. Your previous version is available. " + str(exc), encoding="utf-8")
        if not closed:
            return  # The original window is still running.
        if replaced and backup.exists():
            shutil.copy2(backup, target)
        subprocess.Popen([str(target)], cwd=str(target.parent), env=restart_environment())


class UpdateManager:
    def __init__(self, version, target, cache, close_window):
        self.version = version
        self.target = Path(target).resolve() if target else None
        self.cache = Path(cache)
        self.close_window = close_window
        self.lock = threading.RLock()
        self.release = None
        self.state = {"state": "idle", "current_version": version, "latest_version": None,
                      "progress": 0, "supported": bool(target), "error": None, "install_warning": None, "checked_at": None}
        error_path = self.cache / "last-error.txt"
        if error_path.exists():
            self.state.update(install_warning=error_path.read_text(encoding="utf-8")[:500])
            error_path.unlink()

    def snapshot(self):
        with self.lock:
            return dict(self.state)

    def set_state(self, **values):
        with self.lock:
            self.state.update(values)

    def check(self):
        with self.lock:
            if self.state["state"] in ("checking", "downloading", "installing"):
                return self.snapshot()
            self.state.update(state="checking", error=None)
            threading.Thread(target=self._check, daemon=True, name="HALO update check").start()
            return self.snapshot()

    def _check(self):
        try:
            request = Request(LATEST_URL, headers={"User-Agent": "HALO-Desktop-Updater", "Accept": "application/vnd.github+json"})
            with urlopen(request, timeout=10) as response:
                data = response.read(1024 * 1024 + 1)
            if len(data) > 1024 * 1024:
                raise ValueError("Release metadata is too large.")
            result = release_info(json.loads(data), self.version)
            with self.lock:
                self.release = result
                self.state.update(state="available" if result["available"] else "up_to_date",
                                  latest_version=result["version"], error=None,
                                  checked_at=datetime.now(timezone.utc).isoformat())
        except Exception:
            logging.exception("Could not check for HALO updates")
            self.set_state(state="error", error="Couldn't check for updates. Check your connection and try again.")

    def install(self):
        with self.lock:
            if not self.target:
                raise ValueError("Use the packaged HALO.exe to install updates.")
            if self.state["state"] != "available" or not self.release or not self.release["available"]:
                raise ValueError("Check for an available update first.")
            self.state.update(state="downloading", progress=0, error=None)
            threading.Thread(target=self._install, args=(dict(self.release),), daemon=True, name="HALO update download").start()
            return self.snapshot()

    def _install(self, release):
        directory = None
        try:
            # Verify write access while the app is still open and recoverable.
            with tempfile.TemporaryFile(dir=self.target.parent):
                pass
            directory = self.cache / uuid.uuid4().hex
            staged = directory / "HALO.exe"
            download_release(release, staged, lambda percent: self.set_state(progress=percent))
            self.set_state(progress=100)
            executable = staged
            if getattr(sys, "frozen", False):
                executable = directory / "HALO-Update.exe"
                shutil.copyfile(Path(sys._MEIPASS) / executable.name, executable)
            config = directory / "update.json"
            config.write_text(json.dumps({"target": str(self.target), "sha256": release["sha256"], "pid": os.getpid()}), encoding="utf-8")
            helper = subprocess.Popen([str(executable), "--apply-update", str(config)], cwd=str(directory), env=restart_environment(),
                                      creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
            wait_for_helper(helper, directory)
            self.set_state(state="installing", progress=100)
            self.close_window()
        except Exception as exc:
            if directory and directory.exists():
                (directory / "cancelled").touch()
            logging.exception("Could not prepare the HALO update")
            self.set_state(state="available", progress=0,
                           error="Restart preparation timed out. HALO is still open. Please retry." if isinstance(exc, TimeoutError)
                           else "Update failed. HALO is still open. Check your connection and folder permissions, then retry.")


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--apply-update":
    apply_update(sys.argv[2])
