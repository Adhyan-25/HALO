"""Exercise the actual release artifact only on a disposable Windows build runner."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ram_engine import Engine


def run(exe, *args):
    subprocess.run([str(exe), "/VERYSILENT", "/NORESTART", "/SUPPRESSMSGBOXES", *args],
                   check=True, timeout=240, creationflags=subprocess.CREATE_NO_WINDOW)


if __name__ == "__main__":
    if os.environ.get("GITHUB_ACTIONS") != "true" or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Needs a disposable GitHub-hosted Windows runner")
    with tempfile.TemporaryDirectory() as temp:
        target = Path(temp) / "HALO smoke"
        run(ROOT / "dist/HALO-Setup.exe", "/DIR=" + str(target))
        assert (target / "HALO.exe").is_file()
        assert "Magnitude ICN" in (target / "Third-Party-Notices.txt").read_text(encoding="utf8")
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
        assert not (target / "HALO.exe").exists()
        assert not (target / "engine/bin/magnitude-inference.exe").exists()
