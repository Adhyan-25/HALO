"""Desktop-only Workbench editor. No file contents or output are sent to agents."""
import difflib
import hashlib
import os
from pathlib import Path, PureWindowsPath
import subprocess
import time

import projects
from project_tools import COMMANDS, Refused, _check, _command, _plain, _read, _replace, run_command


def _approve(folder, action, detail):
    if time.monotonic() > folder.expires:
        raise Refused("The connection expired. Choose the project folder again.")
    if not folder.approve(folder.root, "Workbench editor (no model)", action, detail):
        raise Refused("Permission declined. No action taken.")


def _revision(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _items(folder, path, parts):
    _approve(folder, "Browse " + (path or "."), "Show eligible text filenames and folders in the editor only.")
    items = []
    with folder.directory(parts) as root, os.scandir(root) as entries:
        for i, entry in enumerate(entries):
            if i >= projects.MAX_ENTRIES:
                break
            if not projects._public_part(entry.name) or PureWindowsPath(entry.name).is_reserved():
                continue
            try:
                directory = entry.is_dir(follow_symlinks=False)
                info = _check(Path(entry.path), directory)
            except (OSError, Refused):
                continue
            if (directory and len(parts) < projects.MAX_DEPTH) or (
                    not directory and projects._text_name(entry.name) and info.st_size <= projects.MAX_FILE):
                items.append(entry.name + ("/" if directory else ""))
    items.sort(key=lambda s: (not s.endswith("/"), s.casefold()))
    return dict(items=items, commands=COMMANDS, changed=[item for item in items if (path + "/" if path else "") + item in folder.agent_originals])


def _save(folder, path, parts, revision, text):
    if not isinstance(text, str) or not _plain(text):
        raise Refused("Choose plain UTF-8 text.")
    creating = revision is None
    if not creating and folder.editor_revisions.get(path) != revision:
        raise Refused("Open the latest copy before saving changes.")
    with folder.directory(parts[:-1]) as root:
        target = root / parts[-1]
        if creating and target.exists():
            raise Refused("A file already exists here. Open it or choose a new name.")
        before = "" if creating else _read(target)
    if not creating and revision != _revision(before):
        raise Refused("This file changed on disk. Save a copy before reopening it.")
    text = text.replace("\r\n", "\n")
    if "\r\n" in before:
        text = text.replace("\n", "\r\n")
    content = text.encode()
    if len(content) > projects.MAX_FILE:
        raise Refused("Keep the file under 128 KiB.")
    projects._decode_text(content)
    if not creating and text == before:
        return dict(revision=revision)
    changes = difflib.unified_diff(before.splitlines(), text.splitlines(), path, path, lineterm="")
    _approve(folder, ("Create " if creating else "Save ") + path,
             "\n".join(changes) + "\n\nFull new contents\n" + text)
    with folder.directory(parts[:-1]) as root:
        target = root / parts[-1]
        if creating:
            with target.open("xb") as stream:
                stream.write(content)
        else:
            _replace(target, before, text)
    folder.editor_revisions[path] = _revision(text)
    folder.agent_originals.pop(path, None)
    return dict(revision=folder.editor_revisions[path])


def request(folder, body):
    try:
        action, path = body.get("action"), body.get("path")
        directory = action == "list"
        if directory and path == "":
            parts = []
        elif directory and isinstance(path, str):
            parts = projects._public_path(path + "/README")[:-1]
        else:
            parts = projects._public_path(path)
        if any(PureWindowsPath(p).is_reserved() for p in parts):
            raise Refused("Choose a regular project file.")
        if set(body) == {"action", "path"}:
            if directory:
                return _items(folder, path, parts)
            if action == "read":
                _approve(folder, "Open " + path, "Show this file in the editor, including its version before any agent edits this session.")
                with folder.directory(parts[:-1]) as root:
                    text = _read(root / parts[-1])
                folder.editor_revisions[path] = _revision(text)
                return dict(text=text, revision=folder.editor_revisions[path], previous=folder.agent_originals.get(path))
        if action == "save" and set(body) == {"action", "path", "revision", "text"}:
            return _save(folder, path, parts, body["revision"], body["text"])
    except (projects.ProjectError, UnicodeError):
        raise Refused("Choose a supported UTF-8 project file. Hidden and sensitive files are excluded.") from None
    raise Refused("Invalid editor action.")


def terminal(folder, command, node, send):
    started = False
    try:
        argv = _command(command, node)
        _approve(folder, "Run " + command,
                 "This runs with your Windows permissions. Project scripts can change files outside this folder "
                 "and use the network. Output stays in the terminal.\n\n" + subprocess.list2cmdline(argv))
        with folder.directory(()) as root:
            def update(chunk):
                send({"output":chunk} if chunk else {"running":True})
            send({"output":""})
            started = True
            result = run_command(argv, root, progress=update)
        folder.record_check(command, result["exit"])
        send({"result":result})
    except ConnectionError:
        folder.record_check(command, "Interrupted")
        return
    except (Refused, OSError) as exc:
        folder.record_check(command, "Interrupted" if started else "Skipped")
        send({"error":str(exc) if isinstance(exc, Refused) else "Could not run this command."})
