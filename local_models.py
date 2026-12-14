"""Suggest a local Ollama model that fits this computer, and download it on request."""

from __future__ import annotations

import ctypes
import http.client
import json
import math
import os
import re
import shutil
import socket
import subprocess
import threading
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

OLLAMA = "http://127.0.0.1:11434"
OLLAMA_DOWNLOAD_URL = "https://ollama.com/download"

# Qwen 2.5 supports structured JSON output for the shared task router.
# Sizes are the default q4_K_M downloads listed on ollama.com/library/qwen2.5.
CATALOG = [
    {"model": "qwen2.5:1.5b", "size_gb": 0.99, "note": "Fastest; suited to short, direct tasks."},
    {"model": "qwen2.5:3b", "size_gb": 1.9, "note": "Good balance for laptops."},
    {"model": "qwen2.5:7b", "size_gb": 4.7, "note": "Higher reasoning capacity for complex tasks."},
    {"model": "qwen2.5:14b", "size_gb": 9.0, "note": "Best quality; needs a large GPU or lots of RAM."},
]
CATALOG_BYTES = {entry["model"]: round(entry["size_gb"] * 1e9) for entry in CATALOG}
# Additional downloads don't change which Qwen size the fit estimator recommends.
CATALOG_BYTES.update({"gemma3:270m": 292_000_000, "llama3.2:1b": 1_300_000_000,
                      "qwen3:4b": 2_500_000_000, "deepseek-r1:7b": 4_700_000_000})
CATALOG_NAMES = set(CATALOG_BYTES)
_START_LOCK = threading.Lock()
DISK_HEADROOM = 1_000_000_000


def model_disk_free():
    """Free bytes on the model folder's local volume; never return its path."""
    path = Path(os.environ.get("OLLAMA_MODELS") or Path.home() / ".ollama" / "models")
    if not path.is_absolute() or str(path).startswith(("//", "\\")):
        return None
    try:
        while not path.exists() and path != path.parent:
            path = path.parent
        return shutil.disk_usage(path).free
    except OSError:
        return None


def desktop_setup():
    inventory = installed_inventory()
    running = inventory["state"] == "ready"
    return {"running": running, "installed": running or ollama_installed(),
            "models": [entry["name"] for entry in inventory["models"]
                       if entry["name"] in CATALOG_NAMES and not entry["cloud_hint"]],
            "free_bytes": model_disk_free(), "pull": PULLS.snapshot()}


def start_desktop_ollama():
    """Only start the default per-user install, never a command supplied by a page."""
    with _START_LOCK:
        if installed_inventory()["state"] == "ready":
            return {"running": True}
        executable = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe"
        if os.name != "nt" or not executable.is_absolute() or not executable.is_file():
            raise ValueError("Open your Ollama installation, or run HALO-Setup.exe with Ollama selected.")
        env = {k: os.environ[k] for k in ("SystemRoot", "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA",
                                           "APPDATA", "PROGRAMDATA", "OLLAMA_MODELS") if k in os.environ}
        env.update(OLLAMA_HOST="127.0.0.1:11434", OLLAMA_NO_CLOUD="1")
        try:
            proc = subprocess.Popen([str(executable), "serve"], cwd=executable.parent, env=env,
                                    stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                    stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
        except OSError:
            raise ValueError("Could not start Ollama. Open it from the Start menu and check again.") from None
        deadline = time.monotonic() + 15
        while time.monotonic() < deadline:
            time.sleep(.35)
            if installed_inventory()["state"] == "ready":
                return {"running": True}
            if proc.poll() is not None:
                break
        raise ValueError("Ollama isn’t ready. Wait a moment and check again.")


def start_desktop_pull(model):
    if not isinstance(model, str) or model not in CATALOG_BYTES:
        raise ValueError("Choose one of the recommended models.")
    current = desktop_setup()
    if not current["running"]:
        raise ValueError("Open Ollama first, then check again.")
    if model in current["models"]:
        return {"state": "done", "model": model}
    available = current["free_bytes"]
    if available is None:
        raise ValueError("HALO could not check free space on the Ollama model drive.")
    if available < CATALOG_BYTES[model] + DISK_HEADROOM:
        raise ValueError("There isn’t enough free space to safely download this model.")
    return PULLS.start(model)



def hardware() -> dict:
    """Read Windows hardware locally. Missing readings are never guessed."""
    if os.name != "nt":
        return {"cpu": None, "ram_gb": None, "gpu": None}
    adapters = _dxgi_adapters()
    return {"cpu": _cpu_name(), "ram_gb": _ram_gb(), "gpu": max(
        adapters, key=lambda gpu: (gpu["vram_gb"] or 0, gpu["memory_type"] == "shared"), default=None
    )}


def _cpu_name() -> str | None:
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
            value, _ = winreg.QueryValueEx(key, "ProcessorNameString")
        return (value.strip()[:160] or None) if isinstance(value, str) else None
    except (ImportError, OSError):
        return None


def _ram_gb(*, available=False) -> float | None:
    try:
        if os.name == "nt":
            class MemoryStatus(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong),
                            ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong),
                            ("ullTotalVirtual", ctypes.c_ulonglong), ("ullAvailVirtual", ctypes.c_ulonglong),
                            ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            status = MemoryStatus(dwLength=ctypes.sizeof(MemoryStatus))
            if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)):
                return None
            total = status.ullAvailPhys if available else status.ullTotalPhys
        else:
            total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_AVPHYS_PAGES" if available else "SC_PHYS_PAGES")
        return round(total / 1024**3, 1)
    except (AttributeError, OSError, ValueError):
        return None


class _AdapterDesc(ctypes.Structure):
    # DXGI_ADAPTER_DESC1 uses SIZE_T for memory sizes, including >4 GiB.
    _fields_ = [
        ("description", ctypes.c_wchar * 128),
        ("vendor_id", ctypes.c_uint32), ("device_id", ctypes.c_uint32),
        ("subsystem_id", ctypes.c_uint32), ("revision", ctypes.c_uint32),
        ("dedicated_video", ctypes.c_size_t), ("dedicated_system", ctypes.c_size_t),
        ("shared_system", ctypes.c_size_t), ("luid", ctypes.c_uint32 * 2),
        ("flags", ctypes.c_uint32),
    ]


def _adapter_memory(desc: _AdapterDesc) -> dict | None:
    # DXGI_ADAPTER_FLAG_SOFTWARE: exclude CPU renderers from model estimates.
    if desc.flags & 2 or not desc.description.strip():
        return None
    vram = round(desc.dedicated_video / 1024**3, 2)
    memory_type = "dedicated" if vram >= .1 else "shared" if desc.shared_system else "unknown"
    return {"name": desc.description.strip(), "vram_gb": vram if memory_type == "dedicated" else None,
            "memory_type": memory_type}


def _video_usage_mib(desc, pid=None):
    """Read WDDM dedicated memory for the adapter or a single model process."""
    query, counter = ctypes.c_void_p(), ctypes.c_void_p()
    class CounterValue(ctypes.Structure):
        _fields_ = [("status", ctypes.c_uint32), ("value", ctypes.c_int64)]
    try:
        pdh = ctypes.WinDLL("pdh.dll", winmode=0x800)
        if pdh.PdhOpenQueryW(None, 0, ctypes.byref(query)):
            return None
        instance = f"luid_0x{desc.luid[1]:08x}_0x{desc.luid[0]:08x}_phys_0"
        path = rf"\GPU Adapter Memory({instance})\Dedicated Usage"
        if pid is not None:
            path = rf"\GPU Process Memory(pid_{pid}_{instance})\Dedicated Usage"
        value = CounterValue()
        if (pdh.PdhAddEnglishCounterW(query, path, 0, ctypes.byref(counter))
                or pdh.PdhCollectQueryData(query)
                or pdh.PdhGetFormattedCounterValue(counter, 0x400, None, ctypes.byref(value))
                or value.status not in (0, 1) or value.value < 0):
            return None
        return value.value // 2**20
    except (OSError, AttributeError):
        return None
    finally:
        if query:
            pdh.PdhCloseQuery(query)


def _working_set_mib(process):
    """Resident pages for a local server, including file-backed pages."""
    if os.name != "nt" or process is None:
        return None
    try:
        # PROCESS_MEMORY_COUNTERS starts with cb, PageFaultCount and two SIZE_Ts.
        counters = ctypes.create_string_buffer(8 + 8 * ctypes.sizeof(ctypes.c_size_t))
        handle = ctypes.c_void_p(int(process._handle))
        if ctypes.windll.kernel32.K32GetProcessMemoryInfo(handle, counters, len(counters)):
            return ctypes.c_size_t.from_buffer(counters, 8 + ctypes.sizeof(ctypes.c_size_t)).value // 2**20
    except (AttributeError, OSError, TypeError, ValueError):
        pass
    return None


def _dxgi_adapters(*, usage=False, pids=()) -> list[dict]:
    """EnumAdapters1 and GetDesc1 from the Windows system DXGI library."""
    factory = ctypes.c_void_p()
    adapters = []

    def call(obj, slot, result, args, *values):
        vtable = ctypes.cast(obj, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p)))[0]
        return ctypes.WINFUNCTYPE(result, ctypes.c_void_p, *args)(vtable[slot])(obj, *values)

    try:
        create = ctypes.WinDLL("dxgi.dll", winmode=0x800).CreateDXGIFactory1
        create.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_void_p)]
        create.restype = ctypes.c_int32
        iid = (ctypes.c_ubyte * 16).from_buffer_copy(uuid.UUID("770aae78-f26f-4dba-a829-253c83d1b387").bytes_le)
        if create(ctypes.byref(iid), ctypes.byref(factory)) < 0 or not factory:
            return adapters
        for index in range(32):
            adapter = ctypes.c_void_p()
            if call(factory, 12, ctypes.c_int32, (ctypes.c_uint32, ctypes.POINTER(ctypes.c_void_p)),
                    index, ctypes.byref(adapter)) < 0 or not adapter:
                break
            try:
                desc = _AdapterDesc()
                if call(adapter, 10, ctypes.c_int32, (ctypes.POINTER(_AdapterDesc),), ctypes.byref(desc)) >= 0:
                    gpu = _adapter_memory(desc)
                    if gpu:
                        if usage:
                            used = _video_usage_mib(desc)
                            gpu["free_mib"] = None if used is None else max(0, (desc.dedicated_video >> 20) - used)
                            gpu["processes"] = {pid: _video_usage_mib(desc, pid) for pid in pids}
                        adapters.append(gpu)
            finally:
                call(adapter, 2, ctypes.c_uint32, ())
    except (AttributeError, OSError, ValueError):
        pass
    finally:
        if factory:
            call(factory, 2, ctypes.c_uint32, ())
    return adapters


def ollama_installed() -> bool:
    return bool(shutil.which("ollama")) or (
        os.name == "nt" and (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe").exists())


def ollama_status() -> dict:
    """Whether Ollama is installed/running and which models it has."""
    installed = ollama_installed()
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=1) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {"installed": installed, "running": False, "models": [], "download_url": OLLAMA_DOWNLOAD_URL}
    models = [{"model": str(m.get("name") or m.get("model")), "size_gb": round(int(m.get("size") or 0) / 1e9, 2)}
              for m in payload.get("models", []) if isinstance(m, dict)]
    return {"installed": True, "running": True, "models": models, "download_url": OLLAMA_DOWNLOAD_URL}



_INVENTORY_BYTES = 1024 * 1024
_INVENTORY_MODELS = 100
_INVENTORY_TAG = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@-]{0,179}")
_INVENTORY_DIGEST = re.compile(r"(?:sha256:)?([a-fA-F0-9]{64})")


def parse_inventory(payload: object) -> dict:
    """Read bounded Ollama metadata without promoting tags to routing entries."""
    models = payload.get("models") if isinstance(payload, dict) else None
    if not isinstance(models, list):
        raise ValueError("Missing Ollama model list")
    entries = {}
    for entry in models[:_INVENTORY_MODELS]:
        if not isinstance(entry, dict):
            continue
        name = entry.get("name") or entry.get("model")
        if not isinstance(name, str) or not _INVENTORY_TAG.fullmatch(name):
            continue
        digest = entry.get("digest")
        match = _INVENTORY_DIGEST.fullmatch(digest) if isinstance(digest, str) else None
        size = entry.get("size")
        row = {"name": name, "digest": match[1].lower() if match else None,
               "size_bytes": size if type(size) is int and 0 < size <= 10**15 else None,
               "cloud_hint": bool(entry.get("remote_host") or entry.get("remote_model"))}
        if name not in entries:
            entries[name] = row
        else:
            previous = entries[name]
            if previous["digest"] != row["digest"]:
                previous["digest"] = None
                previous["size_bytes"] = None
            previous["cloud_hint"] |= row["cloud_hint"]
    return {"models": list(entries.values()), "truncated": len(models) > _INVENTORY_MODELS}


class _NoInventoryRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def installed_inventory() -> dict:
    """Request metadata only. Never follow redirects or use a configured HTTP proxy."""
    try:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoInventoryRedirect())
        with opener.open(OLLAMA + "/api/tags", timeout=1.5) as response:
            data = response.read(_INVENTORY_BYTES + 1)
        if len(data) > _INVENTORY_BYTES:
            raise ValueError("Ollama model list too large")
        return {"state": "ready", **parse_inventory(json.loads(data))}
    except (OSError, ValueError, RecursionError):
        return {"state": "unavailable", "models": [], "truncated": False}


def suggest(hw: dict, installed: list[str], *, context_tokens: int = 4096) -> dict:
    """Estimate conservative model memory fit. A fit is not a speed guarantee."""
    if type(context_tokens) is not int or not 2048 <= context_tokens <= 16384:
        raise ValueError("Context must be a whole number from 2,048 through 16,384 tokens.")

    def memory(value):
        return float(value) if (
            isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and 0 < value <= 4096
        ) else None

    gpu = hw.get("gpu") or {}
    memory_type = gpu.get("memory_type")
    vram = memory(gpu.get("vram_gb")) if memory_type == "dedicated" else None
    ram = memory(hw.get("ram_gb"))
    context_gib = context_tokens / 1024 * 0.12
    memory_notes = []
    if memory_type == "shared":
        memory_notes.append("Shared GPU memory is not counted separately from system RAM.")
    if vram is None:
        memory_notes.append("Dedicated GPU fit could not be estimated.")
    if ram is None:
        memory_notes.append("System RAM fit could not be estimated.")
    options = []
    for entry in CATALOG:
        size = entry["size_gb"]
        # Treat the published decimal download size as GiB to conservatively
        # budget for quantized weights. Cache and overhead are assumptions, not Ollama measurements.
        gpu_need = math.ceil((size * 1.2 + context_gib + .55) * 100) / 100
        ram_need = math.ceil((size * 1.4 + context_gib + 3.5) * 100) / 100
        on_gpu = vram is not None and vram >= gpu_need
        on_cpu = ram is not None and ram >= ram_need
        fits = on_gpu or on_cpu
        options.append({
            **entry, "fits": fits, "runs_on": "gpu" if on_gpu else "cpu" if on_cpu else None,
            "fit_status": "estimated-fit" if fits else "unknown" if vram is None and ram is None else "not-fit",
            "estimated_gpu_gib": gpu_need, "estimated_ram_gib": ram_need,
            "installed": entry["model"] in installed,
        })
    gpu_options = [o for o in options if o["runs_on"] == "gpu"]
    # Prefer a small CPU model for responsiveness; larger estimated fits remain visible.
    cpu_options = [o for o in options if o["runs_on"] == "cpu" and o["size_gb"] <= 2]
    if gpu_options:
        best = gpu_options[-1]["model"]
        reason = f"Estimated fit in {vram:g} GiB of dedicated GPU memory."
    elif cpu_options:
        best = cpu_options[-1]["model"]
        reason = f"A smaller CPU model estimated to fit in {ram:g} GiB of system RAM."
    else:
        best = None
        reason = ("Memory could not be read. Enter actual memory to estimate fit."
                  if vram is None and ram is None else
                  "No recommended model fits the known memory and context assumptions.")
    return {
        "recommended": best, "reason": reason, "options": options,
        "assumptions": {
            "context_tokens": context_tokens, "approximate_context_gib": round(context_gib, 2),
            "ram_gib": ram, "dedicated_vram_gib": vram, "memory_notes": memory_notes,
            "summary": ("Quantized download sizes are treated as GiB for conservatism. "
                        "Dedicated GPU memory is assessed separately from CPU RAM. "
                        "Context cache and overhead are estimates; available memory and speed can vary."),
        },
    }


def overview() -> dict:
    status = ollama_status()
    hw = {"cpu": None, "ram_gb": None, "gpu": None}
    return {"hardware": hw, "ollama": status, "suggestion": suggest(hw, [m["model"] for m in status["models"]]),
            "pull": PULLS.snapshot()}


class PullManager:
    """Download one approved model over the fixed Ollama loopback API."""

    def __init__(self, on_done=None):
        self.on_done = on_done
        self.lock = threading.Lock()
        self._socket = None
        self.state = {"state": "idle", "model": None, "completed": 0, "total": 0, "status": None, "error": None}

    def snapshot(self) -> dict:
        with self.lock:
            return dict(self.state)

    def start(self, model: str) -> dict:
        if model not in CATALOG_NAMES:
            raise ValueError("Choose one of the suggested models.")
        with self.lock:
            if self.state["state"] in ("pulling", "canceling"):
                return dict(self.state)
            self.state = {"state": "pulling", "model": model, "completed": 0, "total": 0,
                          "status": "starting", "error": None}
        threading.Thread(target=self._pull, args=(model,), daemon=True, name="HALO model pull").start()
        return self.snapshot()

    def cancel(self) -> dict:
        with self.lock:
            if self.state["state"] == "pulling":
                self.state["state"] = "canceling"
                if self._socket is not None:
                    try:
                        self._socket.shutdown(socket.SHUT_RDWR)
                    except OSError:
                        pass
            return dict(self.state)

    def _pull(self, model: str):
        connection = http.client.HTTPConnection("127.0.0.1", 11434, timeout=60)
        outcome, error = "error", "Ollama ended the download without confirming it."
        success = False
        try:
            connection.connect()
            with self.lock:
                if self.state["state"] == "canceling":
                    return
                self._socket = connection.sock
            connection.request("POST", "/api/pull", json.dumps({"model": model, "stream": True}),
                               {"Content-Type": "application/json"})
            with connection.getresponse() as response:
                if response.status != 200:
                    raise RuntimeError("Ollama could not start the download. Try again.")
                while line := response.readline(65537):
                    if len(line) > 65536:
                        raise RuntimeError("Ollama sent an invalid progress update.")
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    if event.get("error"):
                        raise RuntimeError("Not enough disk space." if "disk full" in str(event["error"]).lower()
                                           else "Ollama could not finish the download. Try again.")
                    with self.lock:
                        if self.state["state"] == "canceling":
                            break
                        total, completed = event.get("total"), event.get("completed")
                        if type(total) is int and type(completed) is int and 0 <= completed <= total:
                            self.state.update(total=total, completed=completed)
                        if event.get("status") == "success":
                            success = True
                            break
            if success and self.on_done:
                self.on_done()
            if success:
                outcome, error = "done", None
        except (OSError, http.client.HTTPException):
            error = "Ollama isn’t responding. Open Ollama and try again."
        except RuntimeError as exc:
            error = str(exc)
        except (ValueError, TypeError, AttributeError):
            error = "Ollama sent an invalid progress update."
        finally:
            connection.close()
            with self.lock:
                self._socket = None
                if self.state["state"] == "canceling" and outcome != "done":
                    outcome, error = "canceled", None
                self.state.update(state=outcome, status=outcome, error=error)


def _rediscover():
    from providers import discover_local_model
    discover_local_model()


PULLS = PullManager(on_done=_rediscover)
