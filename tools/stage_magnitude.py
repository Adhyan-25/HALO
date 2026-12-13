"""Prepare the CPU and Vulkan subset of the pinned official Windows x64 release for Inno Setup."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ram_engine import BUILD, FILES, verify

ARCHIVE_SHA256 = "f864aa45c5d3978250333bdd610240a47b99e26922dc2a1d1d8cc08c53591d25"


def stage(archive, dest):
    digest = sha256()
    with archive.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    if digest.hexdigest() != ARCHIVE_SHA256:
        raise SystemExit("Unexpected Magnitude archive")
    with tarfile.open(archive, "r:gz") as package:
        for name in FILES:
            source = name.replace("bin/", "runtime/") if name.endswith(".dll") else name
            entry = package.getmember(source)
            if not entry.isfile():
                raise SystemExit("Invalid engine file")
            target = dest / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with package.extractfile(entry) as src, target.open("wb") as out:
                shutil.copyfileobj(src, out)
    verify(dest)
    (dest / "runtime").mkdir(exist_ok=True)
    (dest / "installation.json").write_text(json.dumps(dict(nativeBuild=BUILD, schemaVersion=1)))
    (dest / "cpu.json").write_text(json.dumps(dict(mode="custom", deviceIds=[])))


if __name__ == "__main__":
    stage(Path(sys.argv[1]), ROOT / "dist/engine")
