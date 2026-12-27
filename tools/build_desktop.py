"""Build the Windows x64 portable app from an isolated desktop environment."""
import hashlib
from importlib import metadata
import os
from pathlib import Path
import platform
import re
import runpy
import shutil
import struct
import subprocess
import sys

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build" / "desktop"
DIST = ROOT / "dist"
VERSION = runpy.run_path(str(ROOT / "app_version.py"))["VERSION"]
VERSION = os.environ.get("HALO_DESKTOP_VERSION", VERSION)
if not re.fullmatch(r"\d+\.\d+\.\d+", VERSION):
    raise SystemExit("HALO_DESKTOP_VERSION must use MAJOR.MINOR.PATCH format.")


def write_version_info():
    version = tuple(map(int, VERSION.split("."))) + (0,)
    path = BUILD / "version-info.txt"
    path.write_text(f'''VSVersionInfo(
      ffi=FixedFileInfo(filevers={version!r}, prodvers={version!r}, mask=0x3f,
          flags=0, OS=0x40004, fileType=0x1, subtype=0, date=(0, 0)),
      kids=[StringFileInfo([StringTable('040904B0', [
          StringStruct('FileDescription', 'HALO Desktop'),
          StringStruct('FileVersion', '{VERSION}'),
          StringStruct('ProductName', 'HALO'),
          StringStruct('ProductVersion', '{VERSION}'),
          StringStruct('OriginalFilename', 'HALO.exe')])]),
          VarFileInfo([VarStruct('Translation', [1033, 1200])])])''', encoding="utf-8")
    return path


def write_version_runtime_hook():
    path = BUILD / "version-runtime-hook.py"
    path.write_text(
        "import app_version\n"
        f"app_version.VERSION = {VERSION!r}\n",
        encoding="utf-8",
    )
    return path


def make_icon():
    # Windows and the browser share a still of the home particle canvas.
    with Image.open(ROOT / "web" / "halo-icon.png") as source:
        image = source.convert("RGBA").resize((256, 256), Image.Resampling.LANCZOS)
    path = BUILD / "halo.ico"
    image.save(path, sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
    return path


def pi_preview_args():
    if os.environ.get("HALO_BUILD_PI_PREVIEW") != "1":
        return [], []
    source = ROOT / "tools" / "pi-harness"
    modules = source / "node_modules"
    node = shutil.which("node.exe")
    if not node or not (modules / "@earendil-works" / "pi-agent-core" / "package.json").is_file():
        raise SystemExit("The Pi preview needs the locked Pi installation and Windows Node.js.")
    node = Path(node).resolve()
    node_license = node.parent / "LICENSE"
    if not node_license.is_file():
        raise SystemExit("Cannot bundle Node without its distribution license.")
    # Keep thousands of optional tool files out of the Windows startup path.
    BUILD.mkdir(parents=True, exist_ok=True)
    archive = shutil.make_archive(str(BUILD / "pi-modules"), "zip", modules)
    args = ["--add-binary", f"{node};tools/pi-harness",
            "--add-data", f"{archive};tools/pi-harness"]
    for filename in ("edit-document.mjs", "run-agent.mjs", "agent.mjs", "local-cli.cjs", "preview.mjs", "ollama.mjs", "gemini.mjs"):
        args.extend(("--add-data", f"{source / filename};tools/pi-harness"))
    pi_license = source / "PI-LICENSE"
    if not pi_license.is_file():
        raise SystemExit("Cannot bundle the pinned Pi libraries without their distribution license.")
    notices = ["\nNode.js runtime\n", node_license.read_text(encoding="utf-8", errors="replace"),
               "\nEarendil Pi 1.9.0 (pi-agent-core, pi-ai, pi-schema, pi-telemetry)\n",
               pi_license.read_text(encoding="utf-8")]
    for file in sorted(modules.rglob("*")):
        if file.is_file() and file.name.lower().startswith(("license", "copying", "notice")):
            notices.extend((f"\n{file.relative_to(modules)}\n", file.read_text(encoding="utf-8", errors="replace")))
    return args, notices


def write_notices(pi_notices=()):
    parts = ["HALO Desktop — third-party notices\n"]
    parts.append((ROOT / "web" / "vendor" / "Notices.txt").read_text(encoding="utf-8"))
    pdf_license = ROOT / "web" / "vendor" / "halo-pdf" / "LICENSE"
    if pdf_license.is_file():
        parts.extend(["\nMozilla PDF.js (Apache-2.0)\n", pdf_license.read_text(encoding="utf-8")])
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
    parts.extend(pi_notices)
    parts.append("\nWindows installer only - Magnitude ICN 0.3.29 (CPU and Vulkan, unmodified binary and planner)\n"
                 "https://github.com/magnitudedev/magnitude/tree/c35c9379845cf78a8e6803353f0b670d116206e4\n"
                 "Microsoft Visual C++ runtime libraries and WebView2 bootstrapper (c) Microsoft Corporation.\n"
                 "https://developer.microsoft.com/microsoft-edge/webview2/\n")
    for license_name in ("LICENSE", "LICENSE.llama.cpp"):
        parts.append((ROOT / "tools/magnitude" / license_name).read_text(encoding="utf-8"))
    parts.append("\nWindows installer only - llama.cpp b13171 (CPU and Vulkan)\n"
                 "https://github.com/ggml-org/llama.cpp/releases/tag/b13171\n")
    for license_path in sorted((ROOT / "tools/llama").glob("*LICENSE*")):
        parts.extend([license_path.name, license_path.read_text(encoding="utf-8")])
    path = DIST / "Third-Party-Notices.txt"
    path.write_text("\n".join(parts), encoding="utf-8")
    return path


def main():
    if sys.platform != "win32" or platform.machine().lower() not in ("amd64", "x86_64") or struct.calcsize("P") != 8:
        raise SystemExit("Build this package using 64-bit Python on Windows x64.")
    # Bundle PDF.js from the existing locked npm install, not from the internet.
    subprocess.run(["node", str(ROOT / "scripts" / "stage-pdf-assets.mjs")], cwd=ROOT, check=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    DIST.mkdir(exist_ok=True)
    icon = make_icon()
    version_info = write_version_info()
    version_hook = write_version_runtime_hook()
    pi_args, pi_notices = pi_preview_args()
    if os.environ.get("HALO_BUILD_HALODIVE") == "1":
        companion = ROOT / "build" / "halodive"
        binary = companion / "Halodive.exe"
        if hashlib.sha256(binary.read_bytes()).hexdigest() != "75d58691fed780cbc5ff0c09a29a24b76f03a6cc0f78450c8c3fa8c298c3c891":
            raise SystemExit("Unexpected Halodive binary. Use the pinned Windows release.")
        pi_args.extend(("--add-data", f"{binary};halodive", "--paths", str(companion / "engine"),
                        "--hidden-import", "launcher", "--hidden-import", "windows", "--hidden-import", "grammar"))
        pi_notices.extend(("\nHalodive 0.0.1 for Windows\n", (companion / "LICENSE").read_text(encoding="utf-8")))
        licenses = companion / "ThirdParty"
        if not licenses.is_dir():
            raise SystemExit("Missing Halodive third-party notices.")
        for file in sorted(licenses.rglob("*")):
            if file.is_file():
                pi_notices.extend((f"\n{file.relative_to(licenses)}\n", file.read_text(encoding="utf-8", errors="replace")))
    notices = write_notices(pi_notices)
    subprocess.run([
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", "HALO-Update", "--workpath", str(BUILD / "update-work"),
        "--specpath", str(BUILD), "--distpath", str(BUILD / "update"),
        str(ROOT / "desktop_updates.py"),
    ], cwd=ROOT, check=True)
    subprocess.run(
        [
            sys.executable, "-m", "PyInstaller",
            "--noconfirm", "--clean", "--onefile", "--windowed",
            "--name", "HALO", "--icon", str(icon),
            "--version-file", str(version_info),
            "--runtime-hook", str(version_hook),
            "--workpath", str(BUILD / "pyinstaller"),
            "--specpath", str(BUILD),
            "--distpath", str(DIST),
            "--add-data", f"{ROOT / 'web'};web",
            "--add-data", f"{notices};.",
            "--add-data", f"{BUILD / 'update' / 'HALO-Update.exe'};.",
            *pi_args,
            "--exclude-module", "PyQt5",
            "--exclude-module", "PyQt6",
            "--exclude-module", "PySide2",
            "--exclude-module", "PySide6",
            str(ROOT / "desktop.py"),
        ],
        cwd=ROOT,
        check=True,
    )
    binary = DIST / "HALO.exe"
    digest = hashlib.sha256()
    with binary.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    (DIST / "SHA256SUMS.txt").write_text(digest.hexdigest() + "  HALO.exe\n", encoding="utf-8")
    print(f"Built HALO Desktop {VERSION}: {binary} ({binary.stat().st_size / (1024 * 1024):.1f} MiB)")


if __name__ == "__main__":
    main()
