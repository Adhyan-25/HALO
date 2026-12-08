"""Suggest a local Ollama model that fits this computer, and download it on request."""

from __future__ import annotations

import ctypes
import functools
import json
import logging
import os
import shutil
import subprocess
import threading
import urllib.error
import urllib.request
from pathlib import Path

OLLAMA = "http://127.0.0.1:11434"
OLLAMA_DOWNLOAD_URL = "https://ollama.com/download"

# qwen2.5 follows Ollama's JSON-schema `format`, which HALO's extract/compose checks need.
# Sizes are the default q4_K_M downloads listed on ollama.com/library/qwen2.5.
CATALOG = [
    {"model": "qwen2.5:1.5b", "size_gb": 0.99, "note": "Fastest; may miss citations on longer notes."},
    {"model": "qwen2.5:3b", "size_gb": 1.9, "note": "Good balance for laptops."},
    {"model": "qwen2.5:7b", "size_gb": 4.7, "note": "Most reliable briefs on a typical GPU."},
    {"model": "qwen2.5:14b", "size_gb": 9.0, "note": "Best quality; needs a large GPU or lots of RAM."},
]
CATALOG_NAMES = {entry["model"] for entry in CATALOG}


@functools.cache
def hardware() -> dict:
    """Total RAM and the largest NVIDIA GPU, in GB. Unknown values are None."""
    return {"ram_gb": _ram_gb(), "gpu": _nvidia_gpu()}


def _ram_gb() -> float | None:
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
            total = status.ullTotalPhys
        else:
            total = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
        return round(total / 1024**3, 1)
    except (AttributeError, OSError, ValueError):
        return None


def _nvidia_gpu() -> dict | None:
    # shortcut: NVIDIA only (nvidia-smi); AMD/Intel/Apple GPUs report as no GPU, so suggestions fall back to RAM.
    exe = shutil.which("nvidia-smi")
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"],
                             capture_output=True, text=True, timeout=5,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        gpus = [line.rsplit(",", 1) for line in out.strip().splitlines() if "," in line]
        name, mib = max(gpus, key=lambda g: float(g[1]))
        return {"name": name.strip(), "vram_gb": round(float(mib) / 1024, 1)}
    except (OSError, subprocess.SubprocessError, ValueError):
        return None


def ollama_status() -> dict:
    """Whether Ollama is installed/running and which models it has."""
    installed = bool(shutil.which("ollama")) or (
        os.name == "nt" and (Path(os.environ.get("LOCALAPPDATA", "")) / "Programs/Ollama/ollama.exe").exists())
    try:
        with urllib.request.urlopen(OLLAMA + "/api/tags", timeout=1) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {"installed": installed, "running": False, "models": [], "download_url": OLLAMA_DOWNLOAD_URL}
    models = [{"model": str(m.get("name") or m.get("model")), "size_gb": round(int(m.get("size") or 0) / 1e9, 2)}
              for m in payload.get("models", []) if isinstance(m, dict)]
    return {"installed": True, "running": True, "models": models, "download_url": OLLAMA_DOWNLOAD_URL}


def suggest(hw: dict, installed: list[str]) -> dict:
    """Rank catalog models for this hardware; recommend the largest that fits."""
    vram = (hw.get("gpu") or {}).get("vram_gb")
    ram = hw.get("ram_gb")
    options = []
    for entry in CATALOG:
        size = entry["size_gb"]
        # shortcut: rough headroom rules (weights + context cache + OS); replace with measured load if users report misses.
        on_gpu = vram is not None and vram >= size * 1.2 + 0.5
        on_cpu = ram is not None and ram >= size * 1.5 + 4
        options.append({**entry, "fits": on_gpu or on_cpu, "runs_on": "gpu" if on_gpu else "cpu" if on_cpu else None,
                        "installed": entry["model"] in installed})
    on_gpu = [o for o in options if o["runs_on"] == "gpu"]
    # shortcut: CPU picks are capped at ~2 GB because bigger models fit in RAM but take minutes per task;
    # revisit once runs record real local latency.
    on_cpu = [o for o in options if o["runs_on"] == "cpu" and o["size_gb"] <= 2]
    if on_gpu:
        best, reason = on_gpu[-1], f"Largest model that fits your GPU ({vram} GB)."
    elif on_cpu:
        best, reason = on_cpu[-1], f"Largest model that stays fast on your CPU ({ram} GB RAM, no supported GPU)."
    elif ram is None and vram is None:
        best, reason = options[1], "Couldn't read this computer's memory; this is a safe default."
    else:
        best, reason = options[0], "This computer is below the usual minimum; the smallest model may still run slowly."
    return {"recommended": best["model"], "reason": reason, "options": options}


def overview() -> dict:
    status = ollama_status()
    hw = hardware()
    return {"hardware": hw, "ollama": status, "suggestion": suggest(hw, [m["model"] for m in status["models"]]),
            "pull": PULLS.snapshot()}


class PullManager:
    """Downloads one catalog model at a time through Ollama's /api/pull, tracking progress."""

    def __init__(self, on_done=None):
        self.on_done = on_done
        self.lock = threading.Lock()
        self.state = {"state": "idle", "model": None, "completed": 0, "total": 0, "status": None, "error": None}

    def snapshot(self) -> dict:
        with self.lock:
            return dict(self.state)

    def start(self, model: str) -> dict:
        if model not in CATALOG_NAMES:
            raise ValueError("Choose one of the suggested models.")
        with self.lock:
            if self.state["state"] == "pulling":
                return dict(self.state)
            self.state = {"state": "pulling", "model": model, "completed": 0, "total": 0,
                          "status": "starting", "error": None}
        threading.Thread(target=self._pull, args=(model,), daemon=True, name="HALO model pull").start()
        return self.snapshot()

    def _set(self, **values):
        with self.lock:
            self.state.update(values)

    def _pull(self, model: str):
        request = urllib.request.Request(OLLAMA + "/api/pull", method="POST",
                                         data=json.dumps({"model": model, "stream": True}).encode(),
                                         headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                for line in response:
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    if event.get("error"):
                        raise RuntimeError(str(event["error"])[:300])
                    update = {"status": str(event.get("status", ""))[:120]}
                    if event.get("total"):
                        update.update(total=int(event["total"]), completed=int(event.get("completed") or 0))
                    self._set(**update)
                    if event.get("status") == "success":
                        self._set(state="done", status="success")
                        if self.on_done:
                            self.on_done()
                        return
            raise RuntimeError("Ollama ended the download without confirming it.")
        except urllib.error.URLError:
            self._set(state="error", error="Ollama isn't running. Start Ollama, then try again.")
        except Exception as exc:
            logging.exception("Model pull failed")
            self._set(state="error", error=str(exc) or "The download failed.")


def _rediscover():
    from providers import discover_local_model
    discover_local_model()


PULLS = PullManager(on_done=_rediscover)
