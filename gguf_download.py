"""Resumable, user-selected downloads of pinned GGUF weights."""
import hashlib
from pathlib import Path
import shutil
import urllib.request

from gguf_catalog import MODELS

BLOCK = 1024 * 1024


def folder(root, repo):
    return root / ("HALO-" + repo.split("/")[1])


def catalog(root):
    items = []
    for name, (repo, revision, parts) in MODELS.items():
        dest = folder(root, repo)
        sizes = [p[1] for p in parts]
        paths = [dest / Path(p[0]).name for p in parts]
        complete = False
        saved = 0
        try:
            complete = all(path.is_file() and path.stat().st_size == size for path, size in zip(paths, sizes))
            for path, size in zip(paths, sizes):
                candidate = path if path.is_file() else path.with_suffix(".part")
                if candidate.is_file():
                    saved += min(size, candidate.stat().st_size)
        except OSError:
            pass
        items.append(dict(name=name, repo=repo, revision=revision, size=sum(sizes), parts=len(parts),
                          saved=saved, complete=complete))
    return items


def check_space(root, remaining):
    if shutil.disk_usage(root).free < remaining + 1024**3:
        raise ValueError("Not enough disk space. Choose a different drive or free space and retry.")


def download(root, name, cancel, progress):
    repo, revision, parts = MODELS[name]
    dest = folder(root, repo)
    root.mkdir(parents=True, exist_ok=True)
    dest.mkdir(exist_ok=True)
    if dest.resolve().parent != root.resolve() or dest.is_symlink():
        raise ValueError("Choose a local folder without links.")
    item = next(row for row in catalog(root) if row["name"] == name)
    check_space(root, item["size"] - item["saved"])
    done = 0
    for remote, size, expected in parts:
        if cancel.is_set():
            return
        path = dest / Path(remote).name
        part = path.with_suffix(".part")
        complete = path.exists()
        local = path if complete else part
        offset = 0
        digest = hashlib.sha256()
        if local.is_symlink():
            raise ValueError("Choose a different folder. A model file is a link.")
        if local.exists():
            stat = local.stat()
            if not local.is_file() or stat.st_nlink != 1 or stat.st_size > size:
                raise ValueError("Conflicting files found. Choose another folder.")
            with local.open("rb") as stream:
                for chunk in iter(lambda: stream.read(BLOCK), b""):
                    if cancel.is_set():
                        return
                    digest.update(chunk)
                    offset += len(chunk)
                    progress(done + offset, True)
        if complete and (offset != size or digest.hexdigest() != expected):
            raise ValueError("An existing model file differs. Choose another folder to keep both copies.")
        if offset < size:
            url = f"https://huggingface.co/{repo}/resolve/{revision}/{remote}"
            headers = {"Range": f"bytes={offset}-"} if offset else {}
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as response:
                if response.status == 206:
                    if response.headers.get("Content-Range") != f"bytes {offset}-{size-1}/{size}":
                        raise ValueError("Unexpected download range. Pause and retry.")
                elif response.status == 200:
                    if offset:
                        check_space(dest, size)
                        digest, offset = hashlib.sha256(), 0
                else:
                    raise ValueError("Download unavailable. Try again later.")
                with part.open("ab" if offset else "wb") as stream:
                    for block in iter(lambda: response.read(BLOCK), b""):
                        if cancel.is_set():
                            return
                        offset += len(block)
                        if offset > size:
                            raise ValueError("Unexpected model size. Download stopped.")
                        stream.write(block)
                        digest.update(block)
                        progress(done + offset, False)
        if offset != size:
            raise ValueError("Download interrupted. Select the same model to resume.")
        if digest.hexdigest() != expected:
            part.unlink(missing_ok=True)
            raise ValueError("Model verification failed. Download this part again.")
        if not complete:
            part.rename(path)  # Windows never replaces existing files.
        done += size
    return dest / Path(parts[0][0]).name
