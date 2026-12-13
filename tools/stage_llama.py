"""Stage only the offline server and its pinned CPU and Vulkan dependencies."""
import hashlib
from pathlib import Path
import sys
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import ssd_engine

ARCHIVE_SHA256 = "71436f810fce3195ce5f90603184cc14da31f5401c60d1624ef8c723ff74a0cd"


def stage(archive, dest):
    if hashlib.sha256(archive.read_bytes()).hexdigest() != ARCHIVE_SHA256:
        raise SystemExit("Unexpected llama.cpp archive")
    with zipfile.ZipFile(archive) as package:
        for name in package.namelist():
            if ssd_engine.include(name):
                package.extract(name, dest)
    ssd_engine.verify(dest)


if __name__ == "__main__":
    stage(Path(sys.argv[1]), ROOT / "dist/engine/llama")
