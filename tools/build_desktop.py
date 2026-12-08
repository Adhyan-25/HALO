"""Build the Windows x64 portable app from an isolated desktop environment."""
import hashlib
from importlib import metadata
from pathlib import Path
import platform
import struct
import subprocess
import sys

from PIL import Image, ImageDraw


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build" / "desktop"
DIST = ROOT / "dist"


def make_icon():
    image = Image.new("RGBA", (256, 256), "#f0e8d6")
    draw = ImageDraw.Draw(image)
    draw.ellipse((16, 16, 240, 240), fill="#a5351c")
    draw.line([(96, 64), (96, 154), (166, 154)], fill="#fff4d6", width=16)
    draw.line([(139, 127), (166, 154), (139, 181)], fill="#fff4d6", width=16)
    path = BUILD / "relay.ico"
    image.save(path, sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return path


def write_notices():
    parts = ["Relay Desktop — third-party notices\n"]
    python_license = Path(sys.base_prefix) / "LICENSE.txt"
    if python_license.exists():
        parts.extend(["\nPython runtime\n", python_license.read_text(encoding="utf-8")])
    for distribution in sorted(metadata.distributions(), key=lambda item: item.metadata["Name"].lower()):
        parts.append("\n" + "=" * 72 + "\n")
        parts.append(f"{distribution.metadata['Name']} {distribution.version}\n")
        for file in distribution.files or []:
            if not any(word in file.name.lower() for word in ("license", "copying", "copyright")):
                continue
            path = distribution.locate_file(file)
            if path.is_file() and path.suffix.lower() not in (".py", ".pyc", ".dll"):
                parts.append(path.read_text(encoding="utf-8", errors="replace"))
    path = DIST / "Third-Party-Notices.txt"
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


def main():
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64") or struct.calcsize("P") != 8:
        raise SystemExit("Build this package using 64-bit Python on Windows x64.")
    BUILD.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(exist_ok=True)
    icon = make_icon()
    notices = write_notices()
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean", "--onefile", "--windowed",
            "--name", "Relay", "--icon", str(icon),
            "--workpath", str(BUILD / "pyinstaller"),
            "--specpath", str(BUILD),
            "--distpath", str(DIST),
            "--add-data", f"{ROOT / 'web'};web",
            "--add-data", f"{notices};.",
            "--exclude-module", "PyQt5",
            "--exclude-module", "PyQt6",
            "--exclude-module", "PySide2",
            "--exclude-module", "PySide6",
            str(ROOT / "desktop.py"),
        ],
        cwd=ROOT,
        check=True,
    )
    binary = DIST / "Relay.exe"
    digest = hashlib.sha256()
    with binary.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    (DIST / "SHA256SUMS.txt").write_text(digest.hexdigest() + "  Relay.exe\n", encoding="utf-8")
    print(f"Built {binary} ({binary.stat().st_size / (1024 * 1024):.1f} MiB)")


if __name__ == "__main__":
    main()
