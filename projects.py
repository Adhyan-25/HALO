"""Bounded, read-only project access for roots approved at local process startup."""

from contextlib import contextmanager
from dataclasses import dataclass
import os
import re
import stat


MAX_FILE = 128 * 1024
MAX_FILES = 200
MAX_ENTRIES = 1500
MAX_DEPTH = 8
MAX_ROOTS = 8
_SAFE_PART = re.compile(r"[\w@+ ().-]{1,120}\Z", re.ASCII)
_HEX = re.compile(r"[0-9a-fA-F]{40}(?:[0-9a-fA-F]{24})?\Z")
_SECRET = re.compile(r"(?:^|[._ -])(?:secret[s]?|credential[s]?|cred[s]?|password[s]?|token[s]?|private|key[s]?|env|auth)(?:[._ -]|$)", re.I)
_SENSITIVE_STEMS = ("id_rsa", "id_dsa", "id_ecdsa", "id_ed25519", "service-account", "service_account")
_IGNORE = {"node_modules","vendor","target","dist","build","__pycache__","coverage","venv","secrets","credentials"}
_TEXT = {".c",".cc",".cpp",".cs",".css",".go",".h",".hpp",".html",".java",".js",".json",".jsx",".md",
         ".mjs",".py",".rb",".rs",".sh",".sql",".toml",".ts",".tsx",".txt",".xml",".yaml",".yml"}
_SPECIAL = {"README","LICENSE","COPYING","Makefile","Dockerfile"}


class ProjectError(Exception):
    """Safe public message; filesystem details are not exposed to the browser."""


def supported():
    # Windows path/reparse-point checks need handle-based enumeration, not Path.resolve().
    return (os.name == "posix" and hasattr(os, "O_NOFOLLOW") and hasattr(os, "O_DIRECTORY")
            and os.open in os.supports_dir_fd and os.stat in os.supports_dir_fd
            and os.stat in os.supports_follow_symlinks and os.scandir in os.supports_fd)


def _public_part(name):
    return (bool(_SAFE_PART.fullmatch(name)) and not name.startswith(".") and name.strip(" .") == name
            and name.lower() not in _IGNORE and not name.lower().startswith(_SENSITIVE_STEMS)
            and not _SECRET.search(name))


def _text_name(name):
    return name in _SPECIAL or os.path.splitext(name)[1].lower() in _TEXT


def _public_path(path):
    if not isinstance(path,str) or len(path)>512:
        raise ProjectError("Choose a relative text path within the project.")
    parts=path.split("/")
    if len(parts)>MAX_DEPTH+1 or not all(_public_part(name) for name in parts) or not _text_name(parts[-1]):
        raise ProjectError("Choose a relative text path within the project.")
    return parts


@contextmanager
def _open_dir(parts, parent=None, device=None):
    flags=os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd=os.open("/",flags) if parent is None else os.dup(parent)
    try:
        for part in parts:
            child=os.open(part,flags,dir_fd=fd)
            os.close(fd)
            fd=child
            if device is not None and os.fstat(fd).st_dev!=device:
                raise ProjectError("Project directory is not on the approved filesystem.")
        yield fd
    finally:
        os.close(fd)


def _read_bytes(parent,name,device,limit):
    # Nonblocking open avoids a hang if an entry is replaced by a FIFO.
    def allowed(info):
        return stat.S_ISREG(info.st_mode) and info.st_dev==device and info.st_nlink==1 and info.st_size<=limit
    observed=os.stat(name,dir_fd=parent,follow_symlinks=False)
    if not allowed(observed):
        raise ProjectError("This file is not an available bounded text file.")
    fd=os.open(name,os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,dir_fd=parent)
    with os.fdopen(fd,"rb") as stream:
        info=os.fstat(stream.fileno())
        if not allowed(info) or info.st_ino!=observed.st_ino:
            raise ProjectError("This file changed or is not an available bounded text file.")
        data=stream.read(limit+1)
        if len(data)>limit:
            raise ProjectError("This file exceeds the project text size limit.")
        return data


def _decode_text(data):
    value=data.decode("utf-8")
    if any(ord(char)<32 and char not in "\r\n\t" for char in value):
        raise ProjectError("Preview supports UTF-8 text files only.")
    return value


@dataclass(frozen=True)
class ApprovedRoot:
    path_parts: tuple
    identity: tuple

    @property
    def name(self):
        leaf=self.path_parts[-1]
        return leaf if len(leaf)<=120 and leaf.isprintable() else "Approved project"

    @contextmanager
    def open(self):
        try:
            with _open_dir(self.path_parts) as fd:
                info=os.fstat(fd)
                if (info.st_dev,info.st_ino)!=self.identity:
                    raise ProjectError("Approved project changed. Restart HALO to approve it again.")
                yield fd
        except (OSError,UnicodeError):
            raise ProjectError("Approved project or file is unavailable.") from None

    def files(self):
        files=[]
        remaining=MAX_ENTRIES
        truncated=False
        device=self.identity[0]

        def visit(directory,prefix,depth):
            nonlocal remaining,truncated
            with os.scandir(directory) as entries:
                for entry in entries:
                    if remaining==0 or len(files)>=MAX_FILES:
                        truncated=True
                        return
                    remaining-=1
                    if not _public_part(entry.name):
                        continue
                    path=prefix+entry.name
                    if len(path)>512:
                        truncated=True
                        continue
                    try:
                        info=entry.stat(follow_symlinks=False)
                        if info.st_dev!=device:
                            continue
                        if stat.S_ISDIR(info.st_mode):
                            if depth>=MAX_DEPTH:
                                truncated=True
                                continue
                            with _open_dir((entry.name,),directory,device) as child:
                                visit(child,path+"/",depth+1)
                        elif (stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_size<=MAX_FILE
                              and _text_name(entry.name)):
                            files.append({"path":path,"bytes":info.st_size})
                    except (OSError,ProjectError):
                        continue
        with self.open() as fd:
            visit(fd,"",0)
        return {"files":sorted(files,key=lambda row:row["path"]),"truncated":truncated}

    def read(self,path):
        parts=_public_path(path)
        with self.open() as root, _open_dir(parts[:-1],root,self.identity[0]) as parent:
            data=_read_bytes(parent,parts[-1],self.identity[0],MAX_FILE)
            return {"path":path,"text":_decode_text(data),"bytes":len(data)}

    def git(self):
        device=self.identity[0]
        try:
            with self.open() as root, _open_dir((".git",),root,device) as git:
                head=_read_bytes(git,"HEAD",device,512).decode("ascii").strip()
                if _HEX.fullmatch(head):
                    return {"branch":None,"head":head.lower()}
                if not head.startswith("ref: refs/heads/"):
                    return None
                branch=head.removeprefix("ref: refs/heads/")
                parts=branch.split("/")
                if len(parts)>MAX_DEPTH or not all(
                    _SAFE_PART.fullmatch(part) and part not in (".","..") and part.strip(" .")==part
                    for part in parts
                ):
                    return None
                ref="refs/heads/"+branch
                try:
                    with _open_dir(("refs","heads",*parts[:-1]),git,device) as directory:
                        revision=_read_bytes(directory,parts[-1],device,128).decode("ascii").strip()
                except FileNotFoundError:
                    revision=""
                    packed=_read_bytes(git,"packed-refs",device,256*1024).decode("ascii")
                    for line in packed.splitlines():
                        commit,_,name=line.partition(" ")
                        if name==ref and _HEX.fullmatch(commit):
                            revision=commit
                            break
                return {"branch":branch,"head":revision.lower() if _HEX.fullmatch(revision) else None}
        except (OSError,UnicodeError,ProjectError):
            return None


def approve_roots(paths):
    if not paths:
        return {}
    if not supported():
        raise ProjectError("Project folders are unavailable on this platform.")
    if len(paths)>MAX_ROOTS:
        raise ProjectError("Approve up to eight project folders.")
    roots={}
    for path in paths:
        # Reject network-looking input and overly broad roots, including the home folder itself.
        if os.fspath(path).startswith("//"):
            raise ProjectError("Choose a local project folder.")
        absolute=os.path.abspath(os.path.expanduser(path))
        if absolute in ("/",os.path.abspath(os.path.expanduser("~"))):
            raise ProjectError("Choose a specific project folder, not your home or filesystem root.")
        parts=tuple(absolute.split("/")[1:])
        try:
            with _open_dir(parts) as root:
                info=os.fstat(root)
        except (OSError,ValueError,UnicodeError):
            raise ProjectError("Project folder could not be opened without following links.") from None
        identity=(info.st_dev,info.st_ino)
        if any(item.identity==identity for item in roots.values()):
            continue
        roots["p"+str(len(roots)+1)] = ApprovedRoot(parts,identity)
    return roots
