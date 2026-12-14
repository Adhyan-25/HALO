"""Offline, resident or memory-mapped GGUF inference for the Windows installer."""
import ctypes
import hashlib
import os
from pathlib import Path
import re
import socket
import subprocess

# ggml-org/llama.cpp b13171 Windows Vulkan x64. Hash both names and contents.
BUNDLE = "ea35344e2831ce7236e7df8a3438508fc96026aa36d37522c8869b98c6372404"
FILES = {"llama-server.exe", "llama-server-impl.dll", "llama.dll", "llama-common.dll",
         "mtmd.dll", "ggml.dll", "ggml-base.dll", "ggml-vulkan.dll", "libomp.dll"}
SPLIT = re.compile(r"(.+)-(\d{5})-of-(\d{5})\.gguf", re.I)
CONTEXT = 2048


def include(name):
    return name in FILES or re.fullmatch(r"ggml-cpu-[a-z0-9]+\.dll", name)


def verify(folder):
    digest = hashlib.sha256()
    for item in sorted(folder.iterdir(), key=lambda p: p.name):
        if item.suffix.lower() not in (".exe", ".dll"):
            continue
        digest.update(item.name.encode())
        with item.open("rb") as stream:
            part = hashlib.sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b""):
                part.update(block)
            digest.update(part.digest())
    if digest.hexdigest() != BUNDLE:
        raise ValueError("SSD engine files changed. Run HALO-Setup.exe to repair them.")


def local_drive(p):
    return (p.is_absolute() and not p.drive.startswith("\\")
            and (os.name != "nt" or ctypes.windll.kernel32.GetDriveTypeW(p.anchor) in (2, 3)))


def local_file(path):
    return local_drive(path) and path.is_file() and local_drive(path.resolve(strict=True))


def model_info(path):
    """Resolve standard GGUF splits without copying, concatenating or reading entire weights."""
    if path.suffix.lower() != ".gguf" or "mmproj" in path.name.lower() or ":" in path.name:
        raise ValueError("Choose the main text model GGUF file.")
    split = SPLIT.fullmatch(path.name)
    parts = [path]
    if split:
        count = int(split[3])
        if int(split[2]) != 1 or not 1 <= count <= 99999:
            raise ValueError("Choose the first GGUF part (00001) with all parts together.")
        parts = (path.with_name(f"{split[1]}-{i:05}-of-{count:05}{path.suffix}") for i in range(1, count + 1))
    size = 0
    identity = hashlib.sha256()
    for part in parts:
        if not local_file(part):
            raise ValueError("Choose local GGUF files with every part in the same folder.")
        stat = part.stat()
        with part.open("rb") as stream:
            if stream.read(4) != b"GGUF" or stat.st_size < 24:
                raise ValueError("Invalid GGUF data. Check that the download finished.")
        size += stat.st_size
        identity.update(f"{part}:{stat.st_size}:{stat.st_mtime_ns}".encode())
    return dict(id="local:ssd-" + identity.hexdigest()[:24],
                name=(split[1] if split else path.stem)[:110], size=size, context=CONTEXT)


def discover(data, library=None):
    home = Path.home()
    roots = [data / "models", home / ".magnitude/models/hub", home / ".cache/huggingface/hub"]
    if library:
        roots.insert(1, library)
    found = {}
    for root in roots:
        pattern = "*.gguf" if root == roots[0] else "models--*/snapshots/*/*.gguf"
        if root == library:
            pattern = "HALO-*/*.gguf"
        for path in root.glob(pattern):
            try:
                info = model_info(path)
            except (OSError, ValueError):
                continue
            found[info["id"]] = (path, info)
    return found


def bind_lifetime(process):
    # Windows x64 JOBOBJECT_EXTENDED_LIMIT_INFORMATION. On a crash Windows
    # closes our last handle and tears down the private inference process.
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel.CreateJobObjectW.restype = ctypes.c_void_p
    job = ctypes.c_void_p(kernel.CreateJobObjectW(None, None))
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    limits = (ctypes.c_uint32 * 36)()
    limits[4] = 0x2000  # BasicLimitInformation.LimitFlags = KILL_ON_JOB_CLOSE
    if not (kernel.SetInformationJobObject(job, 9, ctypes.byref(limits), ctypes.sizeof(limits))
            and kernel.AssignProcessToJobObject(job, ctypes.c_void_p(int(process._handle)))):
        error = ctypes.get_last_error()
        kernel.CloseHandle(job)
        raise ctypes.WinError(error)
    return job


def gpu_inventory(folder, env):
    """Use the same Vulkan device names and free-memory view as the bundled server."""
    verify(folder)
    try:
        probe = subprocess.run([str(folder / "llama-server.exe"), "--list-devices"],
                               env=env, cwd=folder, stdin=subprocess.DEVNULL,
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                               timeout=8, check=True, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return {}
    devices = {}
    for device, name, total, free in re.findall(
            rb"^\s*(Vulkan\d+): ([^\r\n]+) \((\d+) MiB, (\d+) MiB free\)", probe.stdout, re.M):
        devices[device.decode()] = (name.decode(errors="replace"), min(int(total), int(free)))
    return devices


class MappedModel:
    def __init__(self, folder, path, info, cpu, env, token):
        verify(folder)
        resident = info.get("resident", False)
        slots = info.get("slots", 1)
        self.path = path
        self.info = info
        self.ready = False
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        args = [str(folder / "llama-server.exe"), "-m", str(path), "--alias", info["id"],
                "--host", "127.0.0.1", "--port", str(self.port), "--offline", "--no-ui",
                "--no-agent", "--no-mmproj", "--no-warmup", "--no-repack", "--load-mode",
                "none" if resident else "mmap", "--lazy-mode", "off" if resident else "on",
                "--parallel", str(slots), "-c", str(info["context"] * slots),
                "-b", "64", "-ub", "32", "--cache-ram", "0", "--reasoning", "off",
                "--no-context-shift", "-t", str(info.get("threads", min(4, os.cpu_count() or 1)))]
        if cpu or (not info.get("full_gpu") and info.get("gpu_mib", 0) * 1024**2 < info["size"] + 512 * 1024**2):
            args.append("--cpu-moe")
        if cpu:
            args.extend(["--device", "none", "--gpu-layers", "0", "--no-op-offload"])
        elif info.get("full_gpu"):
            args.extend(["--device", info["gpu"], "--fit", "off", "--gpu-layers", "all"])
        elif info.get("gpu"):
            args.extend(["--device", info["gpu"], "--fit", "on", "--fit-target", str(info["margin"])])
        else:
            args.extend(["--fit-target", "1024"])
        env["LLAMA_API_KEY"] = token
        self.process = subprocess.Popen(args, cwd=folder, env=env, stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                        creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            self.job = bind_lifetime(self.process)
        except Exception:
            self.process.kill()
            self.process.wait()
            raise

    def stop(self):
        ctypes.windll.kernel32.CloseHandle(self.job)
        if self.process.poll() is None:
            self.process.kill()
        self.process.wait()

    def inventory(self, request):
        if not self.ready:
            try:
                response = request("/v1/models")
            except OSError:
                return []
            if not any(row.get("id") == self.info["id"] for row in response.get("data", [])):
                raise ValueError("Unexpected SSD model. Stop the engine and try again.")
            self.ready = True
        return [dict(self.info, provider="ssd", loaded=True, json=True, disable_reasoning=False)]
