"""Exercise the actual release artifact only on a disposable Windows build runner."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ram_engine import Engine
import ssd_engine


def run(exe, *args):
    subprocess.run([str(exe), "/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES", *args],
                   check=True, timeout=900, creationflags=subprocess.CREATE_NO_WINDOW)


def check_ollama():
    import local_models

    exe = Path(os.environ["LOCALAPPDATA"]) / "Programs/Ollama/ollama.exe"
    assert exe.is_file(), "Ollama was missing after setup"
    print("Verified automatic Ollama installation", flush=True)
    local_models.start_desktop_ollama()
    model = "gemma3:270m"
    local_models.start_desktop_pull(model)
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        state = local_models.PULLS.snapshot()
        if state["state"] == "done":
            assert model in local_models.desktop_setup()["models"]
            print("Verified starter download and installed inventory", flush=True)
            return
        if state["state"] == "error":
            raise RuntimeError(state["error"])
        time.sleep(1)
    raise TimeoutError("Starter download timed out")


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Needs a disposable GitHub-hosted Windows runner")
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp) / "HALO smoke"
        test_ollama = os.environ.get("HALO_TEST_OLLAMA") == "1"
        options = [] if test_ollama else ["/MERGETASKS=!ollama"]
        run(ROOT / "dist/HALO-Setup.exe", "/DIR=" + str(target), *options)
        if test_ollama:
            check_ollama()
        assert (target / "HALO.exe").is_file()
        assert "Magnitude ICN" in (target / "Third-Party-Notices.txt").read_text(encoding="utf8")
        assert "llama.cpp b13171" in (target / "Third-Party-Notices.txt").read_text(encoding="utf8")
        folder = target / "engine/llama"
        ssd_engine.verify(folder)
        subprocess.run([str(folder / "llama-server.exe"), "--version"], cwd=folder, check=True, timeout=60)
        engine = Engine(target / "engine", Path(temp) / "data", None)
        try:
            assert engine.control("start")["state"] == "running"
            inventory = engine.inventory()
            assert inventory["device"] and isinstance(inventory["data"], list)
            engine.stop()
            assert engine.control("cpu")["state"] == "running"
            assert engine.device == "CPU"
        finally:
            engine.close()
        run(target / "unins000.exe")
        assert not (folder / "llama-server.exe").exists()
        assert not (target / "HALO.exe").exists()
        assert not (target / "engine/bin/magnitude-inference.exe").exists()
