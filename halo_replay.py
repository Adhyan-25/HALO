"""Offline replay of one operator-approved text diff, outside the source checkout."""

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile

from projects import MAX_FILE, ProjectError, _open_dir, _public_path, approve_roots

MAX_DIFFERENCE = 64 * 1024
MAX_PATHS = 16
COMMIT_ID = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
FILE_HEADER = re.compile(r"diff --git a/([^ ]+) b/([^ ]+)")
INDEX = re.compile(r"index [0-9a-f]{4,64}\.\.[0-9a-f]{4,64}(?: 100644)?")
HUNK = re.compile(r"@@ -[0-9]{1,8}(?:,([0-9]{1,8}))? \+[0-9]{1,8}(?:,([0-9]{1,8}))? @@(?: .*)?")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def safe_text(text):
    # Do not emit terminal escapes, bidi controls, or other non-printing characters from a diff.
    return "".join(char if char in "\n\t" or char.isprintable() else ascii(char)[1:-1] for char in text)


def bounded_patch(path):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
            raise ProjectError("Choose a regular patch file.")
        raw = stream.read(MAX_DIFFERENCE + 1)
    if not raw or len(raw) > MAX_DIFFERENCE or b"\x00" in raw or not raw.endswith(b"\n"):
        raise ProjectError("Choose a complete UTF-8 Git patch up to 64 KiB.")
    return raw


def patch_targets(raw):
    paths = []
    lines = raw.decode("utf-8").split("\n")[:-1]
    cursor = 0
    while cursor < len(lines):
        header = FILE_HEADER.fullmatch(lines[cursor])
        if not header or header[1] != header[2]:
            raise ProjectError("Only modifications to the same tracked text path are supported.")
        path = header[1]
        _public_path(path)
        if path in paths or len(paths) >= MAX_PATHS:
            raise ProjectError("Choose at most 16 distinct file modifications.")
        paths.append(path)
        cursor += 1
        if cursor < len(lines) and INDEX.fullmatch(lines[cursor]):
            cursor += 1
        if lines[cursor:cursor + 2] != [f"--- a/{path}", f"+++ b/{path}"]:
            raise ProjectError("Only regular tracked text modifications are supported.")
        cursor += 2
        if cursor >= len(lines) or not HUNK.fullmatch(lines[cursor]):
            raise ProjectError("Each modified file needs a text hunk.")
        while cursor < len(lines) and (match := HUNK.fullmatch(lines[cursor])):
            old, new = (int(part) if part is not None else 1 for part in match.groups())
            cursor += 1
            while old or new:
                prefix = lines[cursor][:1] if cursor < len(lines) else ""
                if prefix not in (" ", "+", "-"):
                    raise ProjectError("A text hunk has invalid lengths.")
                old -= prefix in (" ", "-")
                new -= prefix in (" ", "+")
                if old < 0 or new < 0:
                    raise ProjectError("A text hunk has invalid lengths.")
                cursor += 1
                if cursor < len(lines) and lines[cursor] == r"\ No newline at end of file":
                    cursor += 1

    return paths


def git(worktree, *args, patch=None, objects=None):
    # Use only the scratch git-dir and fixed arguments. Do not load source,
    # system, or user config, helpers, hooks, credential stores or PATH overrides.
    g = shutil.which("git", path=os.defpath)
    if not g:
        raise ProjectError("Git is required for offline replay.")
    env = {
        "PATH": os.defpath, "LC_ALL": "C", "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull, "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "", "GIT_NO_LAZY_FETCH": "1", "GIT_ATTR_NOSYSTEM": "1",
    }
    if objects is not None:
        env["GIT_OBJECT_DIRECTORY"] = str(objects)
    result = subprocess.run([g, "--no-pager", "--no-replace-objects", "--literal-pathspecs",
                             "-c", "core.hooksPath=" + os.devnull,
                             "-c", "core.fsmonitor=false", "-c", "core.autocrlf=false",
                             "-c", "commit.gpgSign=false", "-C", str(worktree), *args],
                            input=patch, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env,
                            check=False, timeout=8)
    if result.returncode:
        raise ProjectError("Git could not verify or apply the proposed patch.")
    return result.stdout


def text_blob(raw):
    if b"\x00" in raw:
        raise ProjectError("Replay supports UTF-8 text files only.")
    raw.decode("utf-8")
    return raw


def committed_preimages(worktree, project, base, paths):
    objects = Path("/", *project.path_parts, ".git", "objects")
    data = {}
    with project.open() as fd, _open_dir((".git", "objects"), fd, project.identity[0]) as odb:
        # Unlike a normal checkout this reads the committed object database using
        # the scratch repo's config; object stores pointing outside are not approved.
        try:
            with _open_dir(("info",), odb, project.identity[0]) as info:
                for name in ("alternates", "http-alternates"):
                    try:
                        os.stat(name, dir_fd=info, follow_symlinks=False)
                    except FileNotFoundError:
                        continue
                    raise ProjectError("Use a project with its own local Git objects.")
        except FileNotFoundError:
            pass
        for path in paths:
            row = git(worktree, "ls-tree", "-z", base, "--", path, objects=objects).decode("utf-8")
            if not re.fullmatch(r"100644 blob [0-9a-f]{40,64}\t" + re.escape(path) + "\x00", row):
                raise ProjectError("Every target must be a tracked non-executable text file at the approved base.")
            ref = f"{base}:{path}"
            if int(git(worktree, "cat-file", "-s", ref, objects=objects)) > MAX_FILE:
                raise ProjectError("A target exceeds the 128 KiB text limit.")
            data[path] = text_blob(git(worktree, "cat-file", "blob", ref, objects=objects))
    return data


def replay(root, patch_path, approve=None):
    if not os.path.isabs(root):
        raise ProjectError("Choose an explicit absolute path to a specific Git project.")
    project = next(iter(approve_roots([root]).values()))
    base = (project.git() or {}).get("head")
    if not isinstance(base, str) or not COMMIT_ID.fullmatch(base):
        raise ProjectError("Choose a project with a supported committed Git HEAD.")
    raw = bounded_patch(patch_path)
    paths = patch_targets(raw)

    # mkdtemp creates a new owner-only directory. Never apply inside the source.
    temp_dir = Path(os.environ.get("TMPDIR") or "/tmp")
    if not temp_dir.is_absolute():
        raise ProjectError("Set TMPDIR to an absolute directory outside the project.")
    temp_dir = temp_dir.resolve()
    if temp_dir.is_relative_to(Path("/", *project.path_parts)):
        raise ProjectError("Choose a temporary directory outside the source checkout.")
    worktree = Path(tempfile.mkdtemp(prefix="halo-replay-", dir=temp_dir))
    keep = False
    try:
        git(worktree, "init", "--quiet", "--template=", "--object-format=" + ("sha256" if len(base) == 64 else "sha1"))
        data = committed_preimages(worktree, project, base, paths)
        if (project.git() or {}).get("head") != base:
            raise ProjectError("The committed base changed. Preview again.")
        preimages = {path: digest(preimage) for path, preimage in data.items()}
        patch_hash = digest(raw)
        approval = digest(json.dumps({
            "version": 1, "project": project.identity, "base": base,
            "patch": patch_hash, "preimages": preimages,
        }, sort_keys=True, separators=(",", ":")).encode())
        if approve is not None and not hmac.compare_digest(approve, approval):
            raise ProjectError("Approval does not match. Preview the exact patch again.")
        for path, content in data.items():
            target = worktree / path
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(content)
        git(worktree, "add", "--", *paths)
        git(worktree, "apply", "--index", "--check", "--whitespace=nowarn", "-", patch=raw)
        if approve is None:
            return base, patch_hash, preimages, approval, raw.decode("utf-8"), None
        git(worktree, "-c", "user.name=HALO Replay", "-c", "user.email=halo-replay@localhost",
            "commit", "--quiet", "-m", "Original tracked preimages")
        git(worktree, "apply", "--index", "--whitespace=nowarn", "-", patch=raw)
        changes = git(worktree, "status", "--porcelain=v1", "-z", "--untracked-files=all").decode("utf-8").split("\x00")[:-1]
        if sorted(changes) != sorted(f"M  {path}" for path in paths):
            raise ProjectError("The staged changes do not match the approved file list.")
        for path in paths:
            after = worktree / path
            if not after.is_file() or after.is_symlink() or after.stat().st_size > MAX_FILE:
                raise ProjectError("A result is not a bounded regular text file.")
            text_blob(after.read_bytes())
        keep = True
        return base, patch_hash, preimages, approval, None, worktree
    finally:
        if not keep:
            shutil.rmtree(worktree)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project-root", required=True, help="absolute path to a specific trusted POSIX Git repository")
    parser.add_argument("--patch", required=True, help="local file containing one unified Git diff")
    actions = parser.add_subparsers(dest="action", required=True)
    actions.add_parser("preview", help="show the committed base, preimages, diff, and approval hash")
    apply = actions.add_parser("apply", help="stage the exact approved diff in a new scratch working tree")
    apply.add_argument("--approve", required=True, help="the exact approval SHA-256 displayed by preview")
    args = parser.parse_args(argv)
    try:
        approve = getattr(args, "approve", None)
        if approve is not None and not re.fullmatch(r"[0-9a-f]{64}", approve):
            raise ProjectError("Enter the exact approval SHA-256 from preview.")
        base, patch_hash, preimages, approval, diff, worktree = replay(args.project_root, args.patch, approve)
        if worktree is not None:
            print(f"Worktree: {safe_text(str(worktree))}")
            print("The approved diff is staged there. The original checkout was not changed. No tests were run.")
        else:
            print(f"Committed base: {base}\nPatch SHA-256: {patch_hash}")
            print("Tracked preimages at HEAD (not uncommitted working-tree changes):")
            for path, preimage in preimages.items():
                print(f"  {preimage}  {path}")
            print(safe_text(diff), end="")
            print(f"Approval SHA-256: {approval}")
        return 0
    except ProjectError as error:
        print(str(error), file=sys.stderr)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        print("Could not read or replay the proposal safely as bounded UTF-8 text.", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
