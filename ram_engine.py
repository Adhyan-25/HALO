"""Private CPU-only Magnitude inference for the Windows installer."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import threading
import urllib.request
from tempfile import NamedTemporaryFile

from local_models import _ram_gb

BUILD = "0.1.0+src.3697f81e4f79e21fbf3bf793"
FILES = {
    "bin/magnitude-inference.exe": "805d90f5c1916217fd51bb71bbbb89a41802d17e26ead6e3bff199c0e1918624",
    "catalog/model-planner-inputs.bundle": "61006f59414e31184871a2b68ab0149d87568250bb5141158fa950a0cc4bda24",
    "bin/msvcp140.dll": "0f885b509a685d2bbfa652fed26b5fb31d88fbdab0a978c641d1c7b8aa460aa9",
    "bin/vcruntime140.dll": "d5e4d9a3e835fa679450145d6a7d94e36573a509317111904d9b3712c30d9066",
    "bin/vcruntime140_1.dll": "1f2d41c4aa5db0bc33ebf7b66d72943a817d7ce6cbe880502a9403823633093f",
}
STARTER = "LFM3-1.7B-Q8_0.gguf"
STARTER_URL = ("https://huggingface.co/LiquidAI/LFM3-1.7B-GGUF/resolve/"
               "cd0c74c575b5c416f3011b5b4c298077f26ca8c2/" + STARTER)
STARTER_BYTES = 1_846_238_496
STARTER_SHA = "8f6b24182258205e9e01e21f1f24a1f208c1e8115578825d202ce39976af20b6"
EXE = "bin/magnitude-inference.exe"
engine = None  # Only desktop.py installs an owner.


def verify(root):
    for name, expected in FILES.items():
        digest = hashlib.sha256()
        with (root / name).open("rb") as stream:
            for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                digest.update(chunk)
        if digest.hexdigest() != expected:
            raise ValueError("Engine files changed. Reinstall HALO with HALO-Setup.exe.")


def ready_port(line, pid):
    prefix = b"MAGNITUDE_ICN_READY "
    if line.startswith(prefix):
        msg = json.loads(line[len(prefix):])
        origin = re.fullmatch(r"http://127\.0\.0\.1:(\d{1,5})", msg.get("origin", ""))
        if (origin and msg.get("pid") == pid and msg.get("nativeBuild") == BUILD
                and msg.get("apiVersion") == 2 and 0 < int(origin[1]) < 65536):
            return int(origin[1])
    raise ValueError("The local engine could not start. Run HALO-Setup.exe to repair it.")


def resident_bytes(state):
    if state.get("_tag") == "Assessed":
        for plan in state.get("profiles", []):
            if plan.get("_tag") == "Fits" and plan.get("residency", {}).get("_tag") == "Resident":
                for item in plan.get("memory", []):
                    if item.get("memoryDomainId") == "system":
                        return item.get("requiredBytes")
    return None


class Engine:
    def __init__(self, root, data, picker):
        self.root, self.data, self.picker = root, data, picker
        self.process = self.port = self.token = None
        self.lock = threading.RLock()
        self.closed = False
        self.folder = None
        self.cancel = threading.Event()
        self.progress = self.download_error = None
        self.rescan = False

    def download(self):
        target = self.data / "models" / STARTER
        part = None
        try:
            with urllib.request.urlopen(STARTER_URL, timeout=30) as response, NamedTemporaryFile(
                    dir=target.parent, delete=False, suffix=".part") as out:
                part = Path(out.name)
                digest = hashlib.sha256()
                size = 0
                for block in iter(lambda: response.read(1024 * 1024), b""):
                    if self.cancel.is_set():
                        return
                    size += len(block)
                    if size > STARTER_BYTES:
                        raise ValueError()
                    out.write(block)
                    digest.update(block)
                    self.progress = 100 * size // STARTER_BYTES
            if size != STARTER_BYTES or digest.hexdigest() != STARTER_SHA:
                raise ValueError()
            if not self.cancel.is_set():
                part.rename(target)  # On Windows an existing file is never overwritten.
                self.rescan = True
        except (OSError, ValueError, http.client.HTTPException):
            self.download_error = "Download failed verification or could not finish. Check space and retry."
        finally:
            self.progress = None
            if part:
                part.unlink(missing_ok=True)

    def stop(self):
        with self.lock:
            proc = self.process
            if proc is not None:
                self.port = self.token = None
                proc.stdin.close()  # --exit-on-stdin-eof also covers a parent crash.
                try:
                    proc.wait(timeout=6)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
                proc.stdout.close()
                self.process = None

    def close(self):
        self.closed = True
        self.cancel.set()
        self.stop()

    def start(self):
        verify(self.root)
        self.data.mkdir(parents=True, exist_ok=True)
        (self.data / "models").mkdir(exist_ok=True)
        home = Path.home()
        locations = [("Ollama", home / ".ollama/models"),
                     ("HuggingFaceCache", home / ".magnitude/models/hub"),
                     ("HuggingFaceCache", home / ".cache/huggingface/hub"),
                     ("Folder", self.data / "models")]
        if self.folder:
            locations.append(("Folder", self.folder))
        roots = [dict(kind=kind, path=str(path), enabled=True) for kind, path in locations if path.is_dir()]
        config = self.data / "scan.json"
        config.write_text(json.dumps(dict(roots=roots, added=[], hidden=[], drafters=[])), encoding="utf8")
        args = [str(self.root / EXE), "serve", "--installation", str(self.root / "installation.json"),
                "--bind", "127.0.0.1:0", "--exit-on-stdin-eof", "--model-store", str(self.data / "store"),
                "--cache-root", str(self.data / "cache"), "--local-models-config", str(config),
                "--devices-config", str(self.root / "cpu.json")]
        self.token = secrets.token_hex(32)
        env = {k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA")
               if k in os.environ}
        env["MAGNITUDE_ICN_AUTH_TOKEN"] = self.token
        try:
            if self.closed:
                raise ValueError("HALO is closing.")
            self.process = subprocess.Popen(args, cwd=self.root, env=env, stdin=subprocess.PIPE,
                                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                            creationflags=subprocess.CREATE_NO_WINDOW)
            proc = self.process
            timer = threading.Timer(45, proc.kill)
            timer.start()
            try:
                self.port = ready_port(proc.stdout.readline(2048), proc.pid)
            finally:
                timer.cancel()
        except Exception:
            self.stop()
            raise
        finally:
            config.unlink(missing_ok=True)

    def request(self, path, body=None):
        proc, port, token = self.process, self.port, self.token
        if not port or proc.poll() is not None:
            raise OSError("Engine stopped")
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=300 if body else 4)
        try:
            conn.request("POST" if body else "GET", path, json.dumps(body) if body else None,
                         {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
            response = conn.getresponse()
            if response.status != 200:
                raise OSError("Engine rejected request")
            raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                raise ValueError("Engine response too large")
            return json.loads(raw)
        finally:
            conn.close()

    def inventory(self):
        # Assessments also contain remote catalogue candidates. Never expose those.
        local = self.request("/api/v1/local-models")
        states = {x["subject"]["modelId"]: x["state"] for x in
                  self.request("/api/v1/model-assessments")["models"].get("entries", [])}
        loaded = {x["modelId"] for x in self.request("/api/v1/instances")["instances"]
                  if x["lifecycle"]["_tag"] in ("Loading", "Ready")}
        available = _ram_gb(available=True)
        installed = {x["modelId"] for x in local["models"] if x["files"]}
        ready = []
        for row in self.request("/v1/models")["data"]:
            key = row["id"]
            need = resident_bytes(states.get(key, {}))
            if key not in installed or not need:
                continue
            if key not in loaded and (available is None or need / 2**30 + .5 > available):
                continue
            ready.append(dict(row, ram=round(need / 2**30, 1)))
        scanning = not local["reconciliationComplete"] or any(
            states.get(key, {}).get("_tag") in (None, "Assessing") for key in installed)
        return dict(data=ready, scanning=scanning, available=available, found=len(installed))

    def control(self, action):
        with self.lock:
            if not (self.root / EXE).is_file():
                return {"state": "portable"}
            if action == "cancel":
                self.cancel.set()
            if self.progress is not None:
                return {"state": "downloading", "progress": self.progress}
            if self.download_error:
                error, self.download_error = self.download_error, None
                raise ValueError(error)
            if action == "download":
                if not self.process or (self.data / "models" / STARTER).exists():
                    raise ValueError("Check local models before downloading.")
                self.cancel.clear()
                self.progress = 0
                threading.Thread(target=self.download, name="HALO model download", daemon=True).start()
                return {"state": "downloading", "progress": 0}
            if self.rescan:
                self.rescan = False
                self.stop()
                if action != "stop":
                    action = "start"
            if action == "stop":
                self.stop()
                self.folder = None
            if action == "folder":
                picked = self.picker()
                if picked:
                    folder = Path(picked[0])
                    if not folder.is_absolute() or folder.drive.startswith("\\") or not folder.is_dir():
                        raise ValueError("Choose a local folder with trusted GGUF files.")
                    self.folder = folder
                    self.stop()
                    action = "start"
            if self.process and self.process.poll() is not None:
                self.stop()
                if action != "start":
                    raise ValueError("The local engine stopped. Start it again or choose a smaller model.")
            if action == "start" and not self.process:
                self.start()
            if not self.process:
                return {"state": "off"}
            return {"state": "running", "starter": (self.data / "models" / STARTER).exists()}
