"""Windows Workbench project actions. Only the native host can grant approval."""
from contextlib import contextmanager, ExitStack
import ctypes
import difflib
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import secrets
import shutil
import stat
import subprocess
import tempfile
import threading
import time

import projects


class Refused(Exception):
    """Stop this request without re-prompting for the same permission."""


COMMANDS = (
    "git status --short", "git diff --stat", "git diff --cached --stat", "git log -5 --oneline",
    "node --version", "node --test", "npm test", "npm run test", "npm run build", "npm run lint",
    "npm run typecheck", "npm run check", "python -m pytest -q", "python -m unittest discover",
    "python -m unittest discover -s tests", "cargo check", "cargo test", "cargo build",
    "go test ./...", "go build ./...", "dotnet build", "dotnet test",
)


def _plain(value):
    return not any(c in value for c in "\u202a\u202b\u202c\u202d\u202e\u2066\u2067\u2068\u2069\x00")


def _check(path, directory):
    info = path.lstat()
    if (getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT or
            not (stat.S_ISDIR(info.st_mode) if directory else stat.S_ISREG(info.st_mode) and info.st_nlink == 1)):
        raise Refused("Choose a regular project item without links or junctions.")
    return info


def _lock_directory(stack, path):
    # Hold directory handles without delete sharing so a parent cannot be swapped for a junction.
    if os.name == "nt":
        kernel = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel.CreateFileW.restype = ctypes.c_void_p
        handle = kernel.CreateFileW(str(path), 0, 3, None, 3, 0x02200000, None)
        if handle == ctypes.c_void_p(-1).value:
            raise OSError("Cannot open project folder.")
        stack.callback(kernel.CloseHandle, ctypes.c_void_p(handle))
    return _check(path, True)


class Folder:
    def __init__(self, path, approve):
        self.root = Path(path)
        if (not self.root.is_absolute() or self.root.parent == self.root or ".." in self.root.parts
                or not _plain(str(path)) or (os.name == "nt" and (len(self.root.drive) != 2 or
                ctypes.windll.kernel32.GetDriveTypeW(self.root.anchor) not in (2, 3)))):
            raise Refused("Choose a project folder on a local drive.")
        self.approve = approve
        self.token = secrets.token_urlsafe(32)
        self.editor_revisions = {}
        self.checks = []
        self.agent_originals = {}
        self.expires = time.monotonic() + 1800
        self.identity = None
        with self.directory(()) as root:
            self.identity = root.stat()

    def record_check(self, command, outcome):
        if command in COMMANDS and not command.startswith("git ") and command != "node --version":
            if type(outcome) is int:
                outcome = "Passed" if outcome == 0 else f"Failed (exit {outcome})"
            self.checks.append(f"{command} · {outcome}")
            self.checks = self.checks[-5:]

    def matches(self, token):
        return self.token == token and time.monotonic() <= self.expires

    @contextmanager
    def directory(self, parts):
        with ExitStack() as stack:
            for parent in reversed(self.root.parents):
                if parent != Path(self.root.anchor):
                    _lock_directory(stack, parent)
            info = _lock_directory(stack, self.root)
            if self.identity and not os.path.samestat(self.identity, info):
                raise Refused("Project folder changed. Choose the folder again.")
            current = self.root
            for part in parts:
                current /= part
                _lock_directory(stack, current)
            yield current


def _read(path):
    observed = _check(path, False)
    if observed.st_size > projects.MAX_FILE:
        raise Refused("Choose a text file up to 128 KiB.")
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        if not os.path.samestat(observed, opened) or opened.st_nlink != 1:
            raise Refused("The project file changed.")
        raw = stream.read(projects.MAX_FILE + 1)
    if len(raw) > projects.MAX_FILE:
        raise Refused("The project file is too large.")
    text = projects._decode_text(raw)
    if not _plain(text):
        raise Refused("This file contains unsupported direction controls.")
    return text


def _replace(path, before, after):
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".halo-")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(after.encode("utf-8"))
            stream.flush()
            os.fsync(stream.fileno())
        if _read(path) != before:
            raise Refused("The file changed during review. No edit was applied.")
        if os.name == "nt":
            if not ctypes.windll.kernel32.ReplaceFileW(str(path), name, None, 0, None, None):
                raise OSError("Could not replace file.")
        else:
            shutil.copymode(path, name)
            os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def _command(command, node):
    if command not in COMMANDS:
        raise Refused("Choose a supported project command.")
    program, *args = command.split()
    if program == "node":
        return [node, *args]
    if program == "npm" and os.name == "nt":
        launcher = shutil.which("npm.cmd")
        if launcher:
            script = Path(launcher).parent / "node_modules/npm/bin/npm-cli.js"
            if script.is_file():
                return [node, str(script), *args]
        raise Refused("Install Node.js with npm to run this command.")
    exe = shutil.which(program + (".exe" if os.name == "nt" else ""))
    if not exe:
        raise Refused("Install " + program + " to run this command.")
    return [str(Path(exe).resolve()), *args]


def run_command(argv, root, progress=None):
    env = {k: os.environ[k] for k in ("PATH", "PATHEXT", "SystemRoot", "COMSPEC", "WINDIR",
           "TEMP", "TMP", "USERPROFILE", "HOME", "APPDATA", "LOCALAPPDATA", "ProgramFiles") if k in os.environ}
    env.update(CI="true", GIT_TERMINAL_PROMPT="0", GIT_OPTIONAL_LOCKS="0", NO_COLOR="1")
    limit = 65536 if progress else 4096
    output = bytearray()
    with subprocess.Popen(argv, cwd=root, env=env, shell=False, stdin=subprocess.DEVNULL,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)) as proc:
        job = None
        try:
            if os.name == "nt":
                from ssd_engine import bind_lifetime
                job = bind_lifetime(proc)

            def collect():
                for block in iter(lambda: proc.stdout.read1(4096), b""):
                    output.extend(block[:limit+1-len(output)])

            reader = threading.Thread(target=collect, daemon=True)
            reader.start()
            sent = 0
            deadline = time.monotonic() + 120
            while progress and proc.poll() is None and time.monotonic() < deadline:
                end = min(len(output), limit)
                progress(bytes(output[sent:end]).decode("utf-8", "replace"))
                sent = end
                try:
                    proc.wait(timeout=0.4)
                except subprocess.TimeoutExpired:
                    pass
            code = proc.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            raise Refused("Command stopped after two minutes.") from None
        finally:
            if job:
                ctypes.windll.kernel32.CloseHandle(job)
            if proc.poll() is None:
                proc.kill()
        reader.join(timeout=2)
    return dict(exit=code, output=output[:limit].decode("utf-8", "replace"), truncated=len(output)>limit)


class Actions:
    def __init__(self, folder, model, node):
        self.folder, self.model, self.node = folder, model, node
        self.reads = {}
        self.versions = {}
        self.audit = []
        self.action_count = 0
        self.read_only = False
        self.stopped = threading.Event()
        self.review_lock = threading.Lock()
        self.on_progress = None
        self.index = -1  # The lead runs after the numbered workers.

    def progress(self, phase):
        if self.on_progress:
            self.on_progress(self.index, phase, self.action_count)

    def reviewer(self, role, model=None, index=0):
        worker = Actions(self.folder, role + " - " + (model or self.model), self.node)
        worker.index, worker.on_progress = index, self.on_progress
        worker.read_only = True
        worker.stopped, worker.review_lock = self.stopped, self.review_lock
        return worker

    def ask(self, action, detail=""):
        self.progress("waiting-review")
        with self.review_lock:
            if self.stopped.is_set():
                raise Refused("Project request stopped.")
            self.progress("approval")
            if not self.folder.approve(self.folder.root, self.model, action, detail):
                if self.read_only:
                    self.stopped.set()
                raise Refused("Denied. Project request stopped.")
            self.progress("tool")

    def _listing(self, parts):
        with self.folder.directory(parts) as root:
            names = []
            with os.scandir(root) as entries:
                for i, item in enumerate(entries):
                    if i >= projects.MAX_ENTRIES or len(names) == 80:
                        break
                    if projects._public_part(item.name) and not PureWindowsPath(item.name).is_reserved():
                        directory = item.is_dir(follow_symlinks=False)
                        try:
                            _check(Path(item.path), directory)
                        except (OSError, Refused):
                            continue
                        if directory or projects._text_name(item.name):
                            names.append(item.name + ("/" if directory else ""))
        return sorted(names)

    def _observe(self, key, value):
        version = hashlib.sha256(value.encode()).hexdigest()
        if self.versions.setdefault(key, version) != version:
            self.versions[key] = None  # Conflicting reads cannot be resumed.

    def project_stamp(self):
        root = self.folder
        return hashlib.sha256(json.dumps([str(root.root), root.identity.st_dev,
                                          root.identity.st_ino]).encode()).hexdigest()

    def verify_checkpoint(self, stamp, versions):
        if not self.folder.matches(self.folder.token) or stamp != self.project_stamp():
            raise Refused("Choose the original project folder again.")
        if not isinstance(versions, dict) or not 1 <= len(versions) <= 30:
            raise Refused("Invalid project checkpoint.")
        paths = []
        for key, version in versions.items():
            if (not isinstance(key, str) or not key.startswith(("F:", "D:")) or not _plain(key)
                    or not isinstance(version, str) or len(version) != 64
                    or any(c not in "0123456789abcdef" for c in version)):
                raise Refused("Invalid checkpoint version.")
            rel = key[2:]
            directory = key.startswith("D:")
            try:
                parts = ([] if rel == "." else projects._public_path(rel + "/README")[:-1]) if directory else projects._public_path(rel)
            except projects.ProjectError:
                raise Refused("Invalid checkpoint path.") from None
            if any(PureWindowsPath(part).is_reserved() for part in parts):
                raise Refused("Invalid checkpoint path.")
            paths.append((key, parts, directory))
        self.ask("Check project versions before resuming", "Compare these files and folder listings locally. "
                 "Only a read-only lead can resume.\n\n" + "\n".join(versions))
        for key, parts, directory in paths:
            if self.stopped.is_set() or not self.folder.matches(self.folder.token):
                raise Refused("Project selection expired or stopped.")
            try:
                if directory:
                    value = json.dumps(self._listing(parts))
                else:
                    with self.folder.directory(parts[:-1]) as root:
                        value = _read(root / parts[-1])
                if hashlib.sha256(value.encode()).hexdigest() != versions[key]:
                    raise Refused("Version changed.")
            except (Refused, OSError, projects.ProjectError, ValueError):
                raise Refused("Stale checkpoint. Review the changed or unavailable item again: " + key[2:]) from None
        self.audit.append("Checked project versions. Resumed read-only.")

    def perform(self, name, args):
        if self.folder is None or self.stopped.is_set() or (self.read_only and name not in ("read_file", "list_files", "search_file")):
            raise Refused("This agent cannot perform that action.")
        if not isinstance(args, dict) or self.action_count >= 5:
            raise Refused("Invalid project action.")
        result = self._perform(name, args)
        self.action_count += 1
        return result

    def _perform(self, name, args):
        if not isinstance(name, str):
            raise Refused("Invalid project action.")
        if name == "run_cli" and set(args) == {"command"}:
            command = args["command"]
            argv = _command(command, self.node)
            try:
                self.ask("Run " + command, "This runs with your Windows permissions. Project scripts can change files "
                     "outside this folder and use the network. Output goes to the local model.\n\n" +
                     subprocess.list2cmdline(argv))
            except Refused:
                self.folder.record_check(command, "Skipped")
                raise
            try:
                with self.folder.directory(()) as root:
                    result = run_command(argv, root)
            except (Refused, OSError):
                self.folder.record_check(command, "Interrupted")
                raise
            self.folder.record_check(command, result["exit"])
            self.audit.append(dict(command=command, **result))
            self.reads.clear()
            return result
        if name == "list_files" and set(args) <= {"path"}:
            rel = args.get("path", "")
            if not isinstance(rel, str):
                raise Refused("Invalid folder.")
            parts = [] if rel in ("", ".") else projects._public_path(rel + "/README")[:-1]
            self.ask("List " + (rel or "."), "Share eligible filenames and subfolder names with this local model.")
            names = self._listing(parts)
            self._observe("D:" + (rel or "."), json.dumps(names))
            self.audit.append("Listed " + (rel or "."))
            return names
        rel = args.get("path")
        parts = projects._public_path(rel)
        if any(PureWindowsPath(part).is_reserved() for part in parts):
            raise Refused("Choose a regular project file.")
        if name == "search_file" and set(args) == {"path", "query"}:
            query = args["query"]
            if not isinstance(query, str) or not 1 <= len(query) <= 160 or not query.isprintable() or not _plain(query):
                raise Refused("Choose a short literal search term.")
            self.ask("Search " + rel, "Look for " + json.dumps(query) +
                     " and share up to 10 matching line excerpts with the local model.")
            with self.folder.directory(parts[:-1]) as root:
                source = _read(root / parts[-1])
            self._observe("F:" + rel, source)
            matches = []
            offset = 0
            for number, line in enumerate(source.splitlines(keepends=True), 1):
                index = line.find(query)
                if index >= 0:
                    start = max(0, index - 80)
                    matches.append(dict(line=number, offset=offset+start, text=line[start:start+300]))
                    if len(matches) == 10:
                        break
                offset += len(line)
            self.audit.append("Searched " + rel)
            return matches
        if name == "create_file" and set(args) == {"path", "text"}:
            text = args["text"]
            if not isinstance(text, str) or not 0 < len(text) <= 4000 or not _plain(text):
                raise Refused("Choose a short text file.")
            content = text.encode("utf-8")
            projects._decode_text(content)
            self.ask("Create " + rel, text + "\n\nExact content (JSON string)\n" + json.dumps(text, ensure_ascii=False))
            with self.folder.directory(parts[:-1]) as root:
                with (root / parts[-1]).open("xb") as stream:
                    stream.write(content)
            self.folder.agent_originals.setdefault(rel, "")
            self.audit.append("Created " + rel)
            return {"created": rel}
        if name == "read_file" and set(args) <= {"path", "offset"}:
            offset = args.get("offset", 0)
            if type(offset) is not int or not 0 <= offset <= projects.MAX_FILE:
                raise Refused("Invalid text offset.")
            self.ask("Read " + rel, "Share up to 4,000 characters from offset " + str(offset) + " with this local model.")
            with self.folder.directory(parts[:-1]) as root:
                before = _read(root / parts[-1])
            text = before[offset:offset+4000]
            self._observe("F:" + rel, before)
            self.reads[rel] = (before, text)
            self.audit.append("Read " + rel)
            return dict(text=text, next_offset=offset+len(text) if offset+len(text)<len(before) else None)
        if name != "edit_file" or set(args) != {"path","old_text","new_text"} or rel not in self.reads:
            raise Refused("Read the file with approval before editing it.")
        before, viewed = self.reads[rel]
        old, new = args["old_text"], args["new_text"]
        if not all(isinstance(s, str) and len(s) <= 4000 and _plain(s) for s in (old, new)):
            raise Refused("Choose a short text replacement.")
        projects._decode_text(new.encode())
        if "\r\n" in before:
            old, new = (s.replace("\r\n", "\n").replace("\n", "\r\n") for s in (old, new))
        if not old or old == new or old not in viewed or before.count(old) != 1:
            raise Refused("Choose one unique passage from the last approved read.")
        after = before.replace(old, new, 1)
        if len(after.encode()) > projects.MAX_FILE:
            raise Refused("The edited file is too large.")
        diff = "\n".join(difflib.unified_diff(before.splitlines(), after.splitlines(), rel, rel, lineterm=""))
        self.ask("Edit " + rel, diff + "\n\nExact replacement (JSON strings)\n" +
                 json.dumps([old, new], ensure_ascii=False))
        with self.folder.directory(parts[:-1]) as root:
            _replace(root / parts[-1], before, after)
        self.folder.agent_originals.setdefault(rel, before)
        self.audit.append("Edited " + rel)
        del self.reads[rel]
        return {"edited":rel}
