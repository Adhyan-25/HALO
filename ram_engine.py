"""Private Magnitude and memory-mapped GGUF inference for the Windows installer."""
from collections import Counter
from contextlib import contextmanager
import hashlib
import http.client
import relay_cancel
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import gguf_download
import subprocess
import threading
import time
import urllib.request
from tempfile import NamedTemporaryFile

import ssd_engine
from local_models import _dxgi_adapters, _ram_gb, _working_set_mib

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


def resident_plan(state):
    if state.get("_tag") == "Assessed":
        for plan in state.get("profiles", []):
            if plan.get("_tag") == "Fits" and plan.get("residency", {}).get("_tag") == "Resident":
                return plan.get("memory", [])
    return []


def accelerator_label(hardware):
    ids = hardware.get("selected_executors", [])
    devices = [f"{e['name']} ({e['backend'].upper()})" for device in hardware["physical_devices"]
               if device["kind"] == "gpu" for e in device["executors"]
               if e["id"] in ids and e["availability"]["type"] == "available"]
    return " + ".join(devices) or "CPU"


def memory_usage(plan, lifecycle, available):
    """Return GiB by memory domain. Only a ready instance has measured allocations."""
    ready = lifecycle.get("_tag") == "Ready"
    if ready:
        domains = lifecycle["allocation"]["memoryDomains"]
        sizes = [(d["memoryDomainId"], sum(d[k] for k in
                  ("modelBytes", "contextBytes", "computeBytes", "auxiliaryBytes"))) for d in domains]
    else:
        if any(d["requiredBytes"] > d.get("capacityBytes", d["requiredBytes"]) for d in plan):
            return None
        sizes = [(d["memoryDomainId"], d["requiredBytes"]) for d in plan]
    ram = sum(n for key, n in sizes if key == "system")
    vram = sum(n for key, n in sizes if key.startswith("device-memory:"))
    if not plan or not (ram or vram) or any(n < 0 for _, n in sizes):
        return None
    if not ready and lifecycle.get("_tag") != "Loading" and (available is None or ram / 2**30 + .5 > available):
        return None
    return dict(ram=round(ram / 2**30, 2), vram=round(vram / 2**30, 2), loaded=ready)


def prefer_discrete_vulkan(env):
    # Mixed AMD/NVIDIA ICDs can loop on VK_INCOMPLETE during Vulkan enumeration.
    # Filter only this child process, leaving driver configuration untouched.
    names = {a["name"].lower() for a in _dxgi_adapters()}
    if any("nvidia" in name for name in names) and any("amd radeon" in name for name in names):
        env["VK_LOADER_DRIVERS_SELECT"] = "*nv-vk64.json"


def engine_env():
    return {k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA")
            if k in os.environ}


def valid_slots(value):
    # Earlier Workbench clients sent a two-slot checkbox.
    return type(value) is bool or (type(value) is int and 1 <= value <= 6)


class Engine:
    def __init__(self, root, data, picker, file_picker=None):
        self.file_picker = file_picker
        self.mapped = None
        self.root, self.data, self.picker = root, data, picker
        self.process = self.port = self.token = None
        self.lock = threading.RLock()
        self.closed = False
        self.cpu_only = False
        self.device = "CPU"
        self.folder = None
        self.cancel = threading.Event()
        self.progress = self.download_error = None
        self.rescan = False
        self.library = self.data / "GGUF"
        self.picked = {}
        self.team = None
        self.transfer = None
        self.downloaded = None

    def fetch_gguf(self, name, size):
        def report(count, checking):
            self.transfer = dict(name=name, size=size, received=count, checking=checking)
        try:
            path = gguf_download.download(self.library, name, self.cancel, report)
            if path:
                self.downloaded = ssd_engine.model_info(path)
        except ValueError as exc:
            self.download_error = str(exc)
        except (OSError, http.client.HTTPException):
            self.download_error = "Download stopped. Check the connection and disk space, then resume."
        finally:
            self.transfer = None

    def gguf_choices(self):
        choices = ssd_engine.discover(self.data, self.library)
        for key, path in list(self.picked.items()):
            try:
                info = ssd_engine.model_info(path)
                if info["id"] == key:
                    choices[key] = path, info
                    continue
            except (ValueError, OSError):
                pass
            del self.picked[key]
        return choices

    def disk_options(self):
        installed = (self.root / "llama/llama-server.exe").is_file()
        if not installed:
            return dict(state="off", ssd=False, files=[])
        self.library.mkdir(parents=True, exist_ok=True)
        files = [info for _, info in self.gguf_choices().values()]
        selected = self.downloaded
        self.downloaded = None
        return dict(state="off", ssd=True, files=files, downloaded=selected, available=_ram_gb(available=True),
                    catalog=gguf_download.catalog(self.library), free=shutil.disk_usage(self.library).free,
                    drive=self.library.drive, defaultFolder=self.library == self.data / "GGUF")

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
            if self.team:
                self.team.cancel()
            proc = self.process
            if proc is not None:
                self.port = self.token = None
                if self.mapped:
                    self.mapped.stop()
                    self.process = self.mapped = None
                    return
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

    def child_env(self):
        self.token = secrets.token_hex(32)
        return engine_env()

    def placement(self, model, parallel, probe=True):
        choice = self.gguf_choices().get(model)
        if not choice or not valid_slots(parallel):
            raise ValueError("That GGUF changed or moved. Refresh the model list.")
        slots = 1 + int(parallel) if type(parallel) is bool else parallel
        needed = choice[1]["size"] / 1024**3 + slots
        ram = _ram_gb(available=True)
        pid = self.process.pid if self.process else None
        if ram is not None and pid:
            ram += (_working_set_mib(self.process) or 0) / 1024
        devices = {}
        if probe:
            env = engine_env()
            prefer_discrete_vulkan(env)
            devices = ssd_engine.gpu_inventory(self.root / "llama", env)
        adapters = _dxgi_adapters(usage=True, pids=[pid] if pid else []) if devices else []
        best, gpu, free = None, None, 0
        for device, (name, reported) in devices.items():
            # Only credit the running chat engine's measured allocation on this adapter.
            budgets = [a["free_mib"] + (a.get("processes", {}).get(pid) or 0)
                       for a in adapters if a["name"] == name and a.get("free_mib") is not None]
            available = min([reported, *budgets]) if budgets else reported // 2
            if best is None or available > free:
                best, gpu, free = device, name, available
        return dict(state="placement", needed=round(needed, 2), ram=None if ram is None else round(ram, 2),
                    gpu=gpu, device=best, vram=round(free / 1024, 2), gpuFits=free / 1024 >= needed,
                    ramFits=ram is not None and ram >= needed, running=bool(pid),
                    active=self.mapped.info if self.mapped else None)

    def open_ssd(self, cpu, model, *, resident=False, parallel=False, plan=None):
        if self.process or self.closed:
            raise ValueError("Stop the current engine before loading a GGUF.")
        if model:
            choice = self.gguf_choices().get(model)
            if not choice:
                raise ValueError("That GGUF changed or moved. Refresh the model list.")
            path, info = choice
        else:
            picked = self.file_picker() if self.file_picker else None
            if not picked:
                return
            path = Path(picked[0])
            info = ssd_engine.model_info(path)
            self.picked[info["id"]] = path
        if not valid_slots(parallel):
            raise ValueError("Choose between one and six slots.")
        slots = 1 + int(parallel) if type(parallel) is bool else parallel
        if resident:
            free = _ram_gb(available=True)
            if free is None or free < info["size"] / 1024**3 + slots:
                raise ValueError("Not enough free memory to load this model in RAM. Choose SSD or a smaller model.")
        info = dict(info, resident=resident, slots=slots,
                    context=4096 if slots > 1 else info["context"], **(plan or {}))
        env = self.child_env()
        prefer_discrete_vulkan(env)
        self.mapped = ssd_engine.MappedModel(self.root / "llama", path, info, cpu, env, self.token)
        self.process, self.port = self.mapped.process, self.mapped.port
        self.device = info.get("gpu_name") or ("CPU only" if cpu else "Automatic GPU fit")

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
                "--cache-root", str(self.data / "cache"), "--local-models-config", str(config)]
        env = self.child_env()
        if self.cpu_only:
            args.extend(["--devices-config", str(self.root / "cpu.json")])
        else:
            prefer_discrete_vulkan(env)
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
                self.device = accelerator_label(self.request("/api/v1/hardware"))
            finally:
                timer.cancel()
        except Exception:
            self.stop()
            raise
        finally:
            config.unlink(missing_ok=True)

    def request(self, path, body=None, *, read_stream=None):
        proc, port, token = self.process, self.port, self.token
        if not port or proc.poll() is not None:
            raise OSError("Engine stopped")
        # First-run Vulkan compilation exceeded five minutes on the GTX 1650.
        inference_timeout = 900 if self.device != "CPU" else 300
        if self.mapped:
            inference_timeout = None  # A mapped model can page for hours. Stop engine interrupts the socket.
        conn = http.client.HTTPConnection("127.0.0.1", port, timeout=inference_timeout if body else 8)
        try:
            conn.request("POST" if body else "GET", path, json.dumps(body) if body else None,
                         {"Authorization": "Bearer " + token, "Content-Type": "application/json"})
            relay_cancel.track(conn)
            response = conn.getresponse()
            if response.status != 200:
                raise OSError("Engine rejected request")
            if read_stream and "text/event-stream" in response.getheader("Content-Type", ""):
                return read_stream(response)
            raw = response.read(8_000_001)
            if len(raw) > 8_000_000:
                raise ValueError("Engine response too large")
            return json.loads(raw)
        finally:
            conn.close()

    def inventory(self):
        if self.mapped:
            with self.lock:
                if not self.mapped:
                    raise OSError("Engine stopped")
                rows = self.mapped.inventory(self.request)
                return dict(data=rows, mapped=self.mapped.info, scanning=not rows, device=self.device,
                            available=_ram_gb(available=True))
        # Assessments also contain remote catalogue candidates. Never expose those.
        local = self.request("/api/v1/local-models")
        states = {x["subject"]["modelId"]: x["state"] for x in
                  self.request("/api/v1/model-assessments")["models"].get("entries", [])}
        instances = {x["modelId"]: x["lifecycle"] for x in self.request("/api/v1/instances")["instances"]}
        available = _ram_gb(available=True)
        installed = {x["modelId"] for x in local["models"] if x["files"]}
        ready = []
        for row in self.request("/v1/models")["data"]:
            key = row["id"]
            if key not in installed:
                continue
            usage = memory_usage(resident_plan(states.get(key, {})), instances.get(key, {}), available)
            if usage:
                ready.append(dict(row, **usage))
        scanning = not local["reconciliationComplete"] or any(
            states.get(key, {}).get("_tag") in (None, "Assessing") for key in installed)
        return dict(data=ready, scanning=scanning, available=available, found=len(installed),
                    device=self.device)

    def resources(self):
        """Return numeric machine and GGUF readings only, scoped to this project run."""
        with self.lock:
            pool = self.team
            workers = list(pool.sessions.values()) if pool else []
            engines = [e for e in [self, *workers] if e.mapped and e.process]
            adapters = _dxgi_adapters(usage=True, pids=[e.process.pid for e in engines])
            free = _ram_gb(available=True)
            total = _ram_gb()
            if pool:
                pool.refresh(free, adapters)
            models, drives = [], set()
            for engine in engines:
                info = engine.mapped.info
                path = engine.mapped.path
                if path.drive and len(path.drive) == 2:
                    drives.add(path.anchor.upper())
                readings = [a.get("processes", {}).get(engine.process.pid) for a in adapters]
                measured = [v for v in readings if v is not None]
                models.append(dict(model=info["id"], mode=engine.key[1] if engine is not self else None,
                                   ram=_working_set_mib(engine.process), vram=sum(measured) if measured else None,
                                   mapped=0 if info["resident"] else info["size"] >> 20,
                                   shared=engine is not self and engine.users > 1,
                                   pending=engine is not self and bool(pool.next_plan(engine, free))))
        disks = []
        for drive in drives:
            try:
                disks.append(shutil.disk_usage(drive))
            except OSError:
                continue
        gpus = [a for a in adapters if a["vram_gb"] and a.get("free_mib") is not None]
        return dict(ram=[round((total - free) * 1024), round(total * 1024)] if total and free is not None else None,
                    vram=[sum(max(0, round(a["vram_gb"] * 1024) - a["free_mib"]) for a in gpus),
                          sum(round(a["vram_gb"] * 1024) for a in gpus)] if gpus else None,
                    disk=[sum(d.used for d in disks) >> 20, sum(d.total for d in disks) >> 20] if disks else None,
                    models=models)

    def control(self, action, model=None, parallel=False):
        with self.lock:
            if not (self.root / EXE).is_file():
                return {"state": "portable"}
            if action in ("team-files", "team-add"):
                if not (self.root / "llama/llama-server.exe").is_file():
                    raise ValueError("Install HALO for Windows to run GGUF files.")
                picked_id = None
                if action == "team-add":
                    picked = self.file_picker() if self.file_picker else None
                    if picked:
                        path = Path(picked[0])
                        picked_id = ssd_engine.model_info(path)["id"]
                        self.picked[picked_id] = path
                return dict(state="team-files", picked=picked_id, files=[info for _, info in self.gguf_choices().values()],
                            active=self.mapped.info if self.mapped else None, available=_ram_gb(available=True))
            if action in ("start", "cpu") and not self.process:
                self.cpu_only = action == "cpu"
                action = "start"
            if action == "cancel":
                self.cancel.set()
            transfer = self.transfer
            if transfer:
                return dict(state="transferring", transfer=transfer, pausing=self.cancel.is_set())
            if self.progress is not None:
                return {"state": "downloading", "progress": self.progress}
            if self.download_error:
                error, self.download_error = self.download_error, None
                if not self.process:
                    return dict(self.disk_options(), downloadError=error)
                raise ValueError(error)
            if self.mapped and action not in ("stop", "status", "placement", "use-gpu", "use-ram", "use-ssd"):
                raise ValueError("Stop the SSD engine first.")
            if action in ("ssd-folder", "ssd-download", "ssd-default"):
                if self.process or self.closed or not (self.root / "llama/llama-server.exe").is_file():
                    raise ValueError("Stop the current engine and use the latest installer.")
                if action == "ssd-folder":
                    picked = self.picker()
                    if picked:
                        folder = Path(picked[0])
                        if not ssd_engine.local_drive(folder) or not folder.is_dir() or not ssd_engine.local_drive(folder.resolve()):
                            raise ValueError("Choose a local folder for model downloads.")
                        self.library = folder
                elif action == "ssd-default":
                    self.library = self.data / "GGUF"
                else:
                    if model not in gguf_download.MODELS:
                        raise ValueError("Select a GGUF from the download list.")
                    row = next(item for item in gguf_download.catalog(self.library) if item["name"] == model)
                    gguf_download.check_space(self.library, row["size"] - row["saved"])
                    self.cancel.clear()
                    transfer = dict(name=model, size=row["size"], received=0, checking=False)
                    self.transfer = transfer
                    threading.Thread(target=self.fetch_gguf, args=(model, row["size"]),
                                     name="HALO GGUF download", daemon=True).start()
                    return dict(state="transferring", transfer=transfer)
            if action in ("placement", "use-gpu", "use-ram", "use-ssd"):
                fit = self.placement(model, parallel, probe=action in ("placement", "use-gpu"))
                if action == "placement":
                    return fit
                if action == "use-gpu" and not fit["gpuFits"]:
                    raise ValueError("Not enough GPU memory. Try RAM or SSD.")
                if action == "use-ram" and not fit["ramFits"]:
                    raise ValueError("Not enough free memory. Try SSD.")
                plan = dict(full_gpu=True, gpu=fit["device"], gpu_name=fit["gpu"]) if action == "use-gpu" else None
                self.stop()
                self.folder = None
                self.open_ssd(action == "use-ram", model, resident=action == "use-ram", parallel=parallel, plan=plan)
            if action in ("ssd", "ssd-cpu", "ram", "ram-cpu"):
                self.open_ssd(action.endswith("-cpu"), model, resident=action.startswith("ram"), parallel=parallel)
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
                self.cpu_only = False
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
                failed = self.mapped
                self.stop()
                if failed:
                    raise ValueError("GGUF failed to load or stopped. Check model support and free memory, or retry on CPU.")
                if action != "start":
                    raise ValueError("The local engine stopped. Start it again or choose a smaller model.")
            if action == "start" and not self.process:
                self.start()
            if not self.process:
                return self.disk_options()
            return {"state": "running", "starter": (self.data / "models" / STARTER).exists()}


class AgentModels:
    """Keep temporary GGUF servers separate from the chat engine and its credentials."""

    def __init__(self, parent, stopped, concurrency=1, gpu=True, assignments=()):
        self.remaining = Counter(assignments)
        self.concurrency = concurrency
        self.allow_gpu = gpu
        self.condition = threading.Condition(parent.lock)
        self.parent, self.stopped = parent, stopped
        self.sessions = {}
        self.reserved = 0

    def __enter__(self):
        with self.parent.lock:
            if self.parent.closed or self.parent.team:
                raise ValueError("The model engine is busy or closing.")
            self.devices, self.inventory = {}, {}
            if self.allow_gpu:
                env = engine_env()
                prefer_discrete_vulkan(env)
                self.inventory = ssd_engine.gpu_inventory(self.parent.root / "llama", env)
            self.sample()
            self.parent.team = self
        return self

    def refresh(self, free, adapters):
        # Only credit measured pages back to the pool. A starting server may
        # still need all of its reservation even when Windows reports it free.
        children = [c for c in self.sessions.values() if c.process]
        if free is not None:
            self.budget = free + sum(min(c.reservation, (_working_set_mib(c.process) or 0) / 1024)
                                     for c in children)
        for device, (name, reported) in self.inventory.items():
            readings = []
            for adapter in adapters:
                if adapter["name"] == name and adapter.get("free_mib") is not None:
                    usage = adapter.get("processes", {})
                    owned = sum(usage.get(c.process.pid) or 0 for c in children if c.plan.get("gpu") == device)
                    readings.append(adapter["free_mib"] + owned)
            self.devices[device] = min([reported, *readings]) if readings else reported // 2

    def sample(self):
        pids = [c.process.pid for c in self.sessions.values() if c.process]
        free = _ram_gb(available=True)
        self.refresh(free, _dxgi_adapters(usage=True, pids=pids) if self.inventory else [])
        return free

    def cancel(self):
        with self.parent.lock:
            self.stopped.set()
            self.condition.notify_all()
            for child in self.sessions.values():
                child.close()

    def __exit__(self, *_):
        with self.parent.lock:
            self.parent.team = None
            for child in self.sessions.values():
                child.close()

    @property
    def vram(self):
        reserved = Counter()
        for worker in self.sessions.values():
            if "gpu" in worker.plan:
                reserved[worker.plan["gpu"]] += worker.plan["gpu_mib"]
        return reserved

    def plan_gpu(self, size, slots, child=None):
        # Fit targets are free-memory margins, not hard allocation caps.
        reserved = self.vram
        remaining = {name: free - 768 - reserved[name] for name, free in self.devices.items()}
        if child and "gpu" in child.plan:
            remaining[child.plan["gpu"]] += child.plan["gpu_mib"]
        if not remaining:
            return {}
        device = max(remaining, key=remaining.get)
        pending = max(1, self.concurrency - len(self.sessions) + int(child is not None))
        share = remaining[device] // max(1, (pending + len(remaining) - 1) // len(remaining))
        if share < 512 + (slots - 1) * 128:
            return {}
        target = min(share, int(size / 1024**2 * 1.15) + 512 * slots)
        return dict(gpu=device, gpu_mib=target, margin=self.inventory[device][1] - target)

    def _launch(self, model, mode, slots, report):
        choice = self.parent.gguf_choices().get(model)
        if not choice:
            raise ValueError("This GGUF moved or changed. Refresh team models.")
        path, info = choice
        free = self.sample()
        if free is None or self.budget is None:
            raise ValueError("Could not check available memory.")
        available = min(free, self.budget - self.reserved)
        weights = info["size"] / 1024**3
        pending = max(1, self.concurrency - len(self.sessions))
        resident = mode == "ram" or (mode == "auto" and weights + slots <= available / pending)
        required = slots + (weights if resident else 0)
        if required > available:
            if report and self.sessions and required <= self.budget:
                return None
            raise ValueError("Not enough memory. Try SSD or run fewer agents at once.")
        child = Engine(self.parent.root, self.parent.data, None)
        child.library = self.parent.library
        child.picked[model] = path
        child.key = (model, mode)
        child.users = child.active = 0
        child.fallback = False
        child.pool = self
        child.slots = slots
        child.plan = self.plan_gpu(info["size"], slots)
        self._start(child, model, resident, slots, info["size"])
        return child

    def _start(self, child, model, resident, slots, size):
        child.plan["threads"] = max(1, min(4, (os.cpu_count() or 1) // self.concurrency))
        if resident and child.key[1] == "auto" and (_ram_gb(available=True) or 0) < slots + size / 1024**3:
            resident = False
        child.open_ssd("gpu" not in child.plan, model, resident=resident, parallel=slots, plan=child.plan)
        child.started = time.monotonic()
        child.loaded = False
        child.reservation = slots + (size / 1024**3 if resident else 0)
        self.reserved += child.reservation

    def _ready(self, child, model, slots, report):
        # Only one user may retry a failed load.
        with child.lock:
            if child.closed or self.stopped.is_set() or not child.process:
                raise ValueError("Team stopped.")
            failed = child.process.poll() is not None
            if child.loaded:
                if failed:
                    raise ValueError("The local model stopped.")
                return True
            if not failed and child.inventory()["data"]:
                child.loaded = True
                return True
            # Cold Vulkan compilation and very large GGUF files can take minutes.
            timeout = max(300, child.mapped.info["size"] / (64 * 1024**2))
            if not failed and time.monotonic() - child.started < timeout:
                return False
            if "gpu" not in child.plan and not child.mapped.info["resident"]:
                raise ValueError("The assigned GGUF could not load. Check memory and model compatibility.")
        with self.parent.lock, child.lock:
            if child.loaded or child.fallback:
                return child.loaded
            if self.stopped.is_set() or child.closed:
                raise ValueError("Team stopped.")
            if report:
                report("retry-cpu")
            child.stop()
            child.plan = {"threads": child.plan["threads"]}
            child.fallback = True
            child.open_ssd(True, model, resident=False, parallel=slots, plan=child.plan)
            child.started = time.monotonic()
            self.reserved -= child.reservation - slots
            child.reservation = slots
            return False

    def next_plan(self, child, free):
        if not child.loaded or child.fallback or free is None:
            return
        mode = child.key[1]
        info = child.mapped.info
        slots, size = info["slots"], info["size"]
        resident = info["resident"]
        available = min(free, self.budget - self.reserved)
        pending = max(0, self.concurrency - len(self.sessions))
        if mode == "auto":
            if resident and (free < .75 or available < pending):
                resident = False
            elif (not resident and available >= size / 1024**3 + pending + .75
                  and free >= size / 1024**3 + slots):
                resident = True
        plan = self.plan_gpu(size, slots, child)
        delta = plan.get("gpu_mib", 0) - child.plan.get("gpu_mib", 0)
        # Ignore small changes and leave room for driver allocations.
        if abs(delta) < 256 and resident == info["resident"]:
            return
        return plan, resident

    def _rebalance(self, child, report):
        # Layer placement is fixed at load. Recheck any proposed changes when
        # the next call arrives, and never interrupt a shared generation.
        if child.active:
            return
        change = self.next_plan(child, self.sample())
        if not change:
            return
        plan, resident = change
        size = child.mapped.info["size"]
        if report:
            report("rebalancing")
        with child.lock:
            child.stop()
            self.reserved -= child.reservation
            child.reservation = 0
            child.plan = plan
            child.loaded = False
            self._start(child, child.key[0], resident, child.slots, size)

    def _wait(self, child, report):
        while not self.stopped.is_set():
            if self._ready(child, child.key[0], child.slots, report):
                if report:
                    with child.lock:
                        if child.closed or not child.mapped:
                            raise ValueError("Team stopped.")
                        device = "gpu" if "gpu" in child.plan else "cpu"
                        report(device + ("-ram" if child.mapped.info["resident"] else "-ssd"))
                return
            self.stopped.wait(.2)
        raise ValueError("Team stopped.")

    @contextmanager
    def turn(self, child, report):
        with self.condition:
            if self.stopped.is_set() or child.closed:
                raise ValueError("Team stopped.")
            self._rebalance(child, report)
            child.active += 1
        try:
            self._wait(child, report)
            yield
        finally:
            with self.condition:
                child.active -= 1

    @contextmanager
    def use(self, model, mode, slots, report=None):
        key = (model, mode)
        with self.condition:
            while True:
                if self.stopped.is_set() or self.parent.closed:
                    raise ValueError("Team stopped.")
                child = self.sessions.get(key)
                if not child:
                    child = self._launch(model, mode, slots, report)
                    if child is None:
                        report("waiting-memory")
                        self.condition.wait(1)
                        continue
                    self.sessions[key] = child
                child.users += 1
                break
        try:
            if report:
                report("loading")
            self._wait(child, report)
            yield child
        finally:
            with self.condition:
                child.users -= 1
                if self.remaining[key]:
                    self.remaining[key] -= 1
                    if not self.remaining[key]:
                        del self.remaining[key]
                        self.concurrency = max(1, min(self.concurrency, len(self.remaining)))
                if not child.users:
                    self.sessions.pop(key)
                    self.reserved -= child.reservation
                    child.close()
                    self.condition.notify_all()
