"""User-operated GitHub sync. Never callable as a model tool."""
import os
import json
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

import projects
from project_tools import Refused, _plain, _read

REPO = re.compile(r"[A-Za-z0-9_-]+/[A-Za-z0-9_-][A-Za-z0-9._-]*")
PROTOCOLS = "https:ssh"
BRANCH = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._/-]{0,199}")


def _git(root, *args, index=None):
    exe = shutil.which("git")
    if not exe:
        raise Refused("Install Git for Windows and restart HALO.")
    env = {k:v for k,v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_TERMINAL_PROMPT="0", GIT_LITERAL_PATHSPECS="1", GIT_ALLOW_PROTOCOL=PROTOCOLS)
    if index:
        env["GIT_INDEX_FILE"] = str(index)
    try:
        run = subprocess.run([exe, "-c", "color.ui=false", "-c", "core.fsmonitor=false",
                              "-c", "http.followRedirects=false", *args], cwd=root, env=env,
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                             timeout=150, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        raise Refused("Git timed out. Check the repository status before trying again.") from None
    if run.returncode:
        if b"identity unknown" in run.stderr or b"auto-detect email" in run.stderr:
            raise Refused("Set your Git user.name and user.email before committing.")
        raise Refused("Git could not finish. Check Git sign-in, branch rules, local changes and remote access.")
    return run.stdout.decode("utf-8",errors="strict").rstrip("\n")


def _origin(root, repo):
    url = _git(root,"remote","get-url","--all","origin")
    push = _git(root,"remote","get-url","--push","--all","origin")
    allowed = {prefix + repo.lower() + suffix for prefix in
               ("https://github.com/","git@github.com:","ssh://git@github.com/") for suffix in ("",".git")}
    if url.lower() not in allowed or push != url:
        raise Refused("The fetch and push URLs must both match this GitHub project.")
    return url


def _head(root):
    if Path(_git(root,"rev-parse","--show-toplevel")).resolve() != root.resolve():
        raise Refused("Choose the repository root folder.")
    branch = _git(root,"symbolic-ref","--short","HEAD")
    if not BRANCH.fullmatch(branch):
        raise Refused("Switch to a named branch with a simple Git branch name.")
    return branch, _git(root,"rev-parse","HEAD")


def _approve(folder, action, text):
    if len(text) > 60000 or not _plain(text) or re.search(r"[\x01-\x08\x0b\x0c\x0e-\x1f]",text):
        raise Refused("The review is too large or contains unsupported characters. Select fewer files.")
    if time.monotonic() > folder.expires or not folder.approve(folder.root,"Git (no model)",action,text):
        raise Refused("Permission declined or expired.")
    if time.monotonic() > folder.expires:
        raise Refused("Folder expired. Reconnect before continuing.")


def _files(root):
    raw = _git(root,"status","--porcelain=v1","--no-renames","-z","--untracked-files=all")
    files = []
    for entry in raw.split("\0"):
        if not entry:
            continue
        if entry[:2] not in (" M","??"):
            continue
        try:
            projects._public_path(entry[3:])
        except projects.ProjectError:
            continue
        files.append(entry[3:])
    return files[:200], bool(raw)


def _review(folder, repo, branch, head, target):
    checks = "\n".join(folder.checks) or "Not run in this session."
    return (f"Repository · {repo}\nWorktree · {folder.root}\nSource · {branch} · {head}\n"
            f"Target · {target}\n\nChecks in this folder · results may predate these changes\n{checks}\n\n")


def _commit(folder, repo, branch, head, paths, message):
    root = folder.root
    if (not isinstance(paths,list) or not 1 <= len(paths) <= 40 or not isinstance(message,str)
            or not message.strip() or len(message)>200 or "\n" in message or "\r" in message):
        raise Refused("Select up to 40 text files and enter a one-line commit message.")
    eligible, _ = _files(root)
    if any(path not in eligible for path in paths):
        raise Refused("Refresh changes and select eligible files.")
    if _git(root,"diff","--cached","--name-only","HEAD"):
        raise Refused("Commit or unstage existing staged changes outside HALO first.")
    def contents():
        values = []
        for path in paths:
            parts = projects._public_path(path)
            with folder.directory(parts[:-1]) as directory:
                values.append(_read(directory / parts[-1]))
        return values
    before = contents()
    # Preview the exact staged tree without touching the user's index on denial.
    with tempfile.TemporaryDirectory() as tmp:
        index = Path(tmp)/"index"
        _git(root,"read-tree",head,index=index)
        _git(root,"add","--",*paths,index=index)
        tree = _git(root,"write-tree",index=index)
        diff = _git(root,"diff","--no-ext-diff","--no-textconv","--cached",head,index=index)
        if not diff or "Binary files " in diff:
            raise Refused("Select changed plain text files.")
        _approve(folder,"Commit selected files locally",_review(folder, repo, branch, head, "Local " + branch) + f"{message}\n\n{diff}")
    if contents() != before:
        raise Refused("A selected file changed during review. Refresh changes.")
    if _head(root) != (branch,head) or _git(root,"diff","--cached","--name-only","HEAD"):
        raise Refused("The branch or index changed during review. Refresh changes.")
    _git(root,"add","--",*paths)
    if _head(root) != (branch,head) or _git(root,"write-tree") != tree:
        raise Refused("Files changed during review. Nothing committed. Inspect the Git staging area.")
    _git(root,"commit","-m",message)
    return _git(root,"rev-parse","HEAD")


def _gh():
    exe = shutil.which("gh")
    if not exe:
        raise Refused("Install GitHub CLI from cli.github.com, then restart HALO.")
    return exe


def _api(endpoint, payload=None):
    command = [_gh(), "api", "--hostname", "github.com", endpoint]
    if payload is not None:
        command.extend(["--method", "POST", "--input", "-"])
    try:
        run = subprocess.run(command, input=json.dumps(payload).encode() if payload is not None else b"",
                             stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=40,
                             creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
    except subprocess.TimeoutExpired:
        raise Refused("GitHub timed out. Check GitHub before retrying.") from None
    if run.returncode:
        raise Refused("Check GitHub CLI sign-in, repository access and branch names. A pull request may already exist.")
    return json.loads(run.stdout)


def account(body, approve):
    action, page = body.get("action"), body.get("page",1)
    if type(page) is not int or not 1 <= page <= 1000:
        raise Refused("Invalid repository page.")
    if action == "github-login":
        if not approve("GitHub.com","GitHub CLI","Sign in to GitHub",
                       "Open the GitHub CLI sign-in window. Finish in your browser. GitHub CLI manages the saved login."):
            raise Refused("Sign-in cancelled.")
        subprocess.Popen([_gh(),"auth","login","--hostname","github.com","--web","--git-protocol","https"],
                         creationflags=getattr(subprocess,"CREATE_NEW_CONSOLE",0))
        return {"started": True}
    if action != "github-repos" or not approve("GitHub.com","GitHub CLI","List repositories",
            f"Use the active GitHub CLI account to show repository names and visibility in Workbench (page {page})."):
        raise Refused("Repository access declined.")
    user = _api("user")
    rows = _api(f"user/repos?sort=updated&per_page=100&page={page}")
    return {"login":user["login"],"repos":[{"name":r["full_name"],"private":r["private"]} for r in rows]}


def _branch(name):
    if (not isinstance(name,str) or not BRANCH.fullmatch(name) or ".." in name or name == "HEAD"
            or any(not part or part.startswith(".") or part.endswith((".lock",".")) for part in name.split("/"))):
        raise Refused("Use a valid branch name, such as feature/search.")
    return name


def _change_branch(folder, repo, action, branch, head, name, destination):
    root = folder.root
    name = _branch(name)
    if action != "worktree" and _files(root)[1]:
        raise Refused("Commit your changes first or create an isolated worktree.")
    if action == "worktree":
        if not destination or destination.root == root or root in destination.root.parents or any(destination.root.iterdir()):
            raise Refused("Select an empty folder outside the checkout.")
        detail = f"Create a new branch and checkout in {destination.root}. Only committed files are included. The checkouts share Git history."
    else:
        detail = "Create a local branch and switch to it." if action == "branch" else "Switch to the selected local branch."
    _approve(folder,{"branch":"Create branch","switch":"Switch branch","worktree":"Create isolated worktree"}[action],
             f"{repo}\nFrom {branch} · {head}\nTo {name}\n{detail}")
    if _head(root) != (branch,head):
        raise Refused("The checkout changed. Refresh before trying again.")
    if action == "worktree":
        with destination.directory(()) as dest:
            if any(dest.iterdir()):
                raise Refused("The destination is no longer empty.")
            _git(root,"worktree","add","-b",name,str(dest),head)
        return destination
    if _files(root)[1]:
        raise Refused("The working tree changed during approval.")
    if action == "branch":
        _git(root,"switch","--no-overwrite-ignore","-c",name,head)
    else:
        _git(root,"switch","--no-overwrite-ignore","--no-guess",name)
    folder.editor_revisions.clear()
    folder.agent_originals.clear()
    return folder


def _pull_request(folder, repo, branch, head, body):
    base = _branch(body.get("base"))
    _branch(branch)
    title, description = body.get("title"), body.get("description","")
    if (base == branch or not isinstance(title,str) or not 1 <= len(title.strip()) <= 200
            or not isinstance(description,str) or len(description)>4000 or "\n" in title or "\r" in title):
        raise Refused("Enter a title and a different base branch.")
    def tip(name):
        return _api(f"repos/{repo}/git/ref/heads/{name}")["object"]["sha"]

    _approve(folder, "Read GitHub comparison", f"{repo} · {branch} → {base}\nRead the two branch tips for review.")
    if tip(branch) != head:
        raise Refused("Push the reviewed commit before opening a pull request.")
    target = tip(base)
    if not isinstance(target, str) or not re.fullmatch("[a-f0-9]{40}", target):
        raise Refused("Check the target branch on GitHub.")
    try:
        diff = _git(folder.root, "diff", "--no-ext-diff", "--no-textconv", target + "..." + head)
    except Refused:
        raise Refused("Fetch the target branch in Git and review again.") from None
    if not diff or "Binary files " in diff:
        raise Refused("No reviewable text diff. Check the branches on GitHub.")
    detail = _review(folder, repo, branch, head, base + " · " + target)
    _approve(folder, "Publish draft pull request", detail + f"{title}\n\n{description}\n\n{diff}")
    if _head(folder.root) != (branch,head) or tip(branch) != head or tip(base) != target:
        raise Refused("A branch changed during review. Refresh and review the new comparison.")
    result = _api(f"repos/{repo}/pulls",dict(head=branch,base=base,title=title,body=description,draft=True))
    return int(result["number"])


def request(folder, body, destination=None):
    extra = {}
    repo, action = body.get("repo"), body.get("action")
    if not isinstance(repo,str) or not REPO.fullmatch(repo) or len(repo)>150:
        raise Refused("Set a GitHub owner/repository in Edit project.")
    with folder.directory(()) as root:
        if action == "clone":
            if any(root.iterdir()):
                raise Refused("Choose an empty folder for cloning.")
            url = "https://github.com/" + repo + ".git"
            _approve(folder,"Clone GitHub repository",url + "\nDownload the default branch into this empty folder.")
            if _git(root,"ls-remote","--get-url",url) != url:
                raise Refused("Git would rewrite the clone URL. Use the exact GitHub address.")
            _git(root,"clone","--single-branch","--",url,".")
        elif action not in ("status","pull","commit","push","branch","switch","worktree","pr"):
            raise Refused("Unknown sync action.")
        elif action == "status":
            _approve(folder,"Inspect local Git changes",repo + "\nRead branch, revision and eligible filenames. No network access.")
        branch, head = _head(root)
        url = _origin(root,repo)
        target = "refs/heads/" + branch
        if action not in ("status","clone") and (body.get("head"),body.get("branch")) != (head,branch):
            raise Refused("Branch changed. Refresh before proceeding.")
        if action in ("branch","switch","worktree"):
            folder = _change_branch(folder,repo,action,branch,head,body.get("name"),destination)
            root = folder.root
            branch, head = _head(root)
            if action == "worktree":
                extra["checkout"] = dict(id=folder.token,name=root.name,path=str(root))
        elif action == "pr":
            extra["pr"] = _pull_request(folder,repo,branch,head,body)
        elif action == "commit":
            head = _commit(folder,repo,branch,head,body.get("files"),body.get("message"))
        elif action == "pull":
            if _files(root)[1]:
                raise Refused("Finish or move local changes before pulling.")
            _approve(folder,"Pull from GitHub",f"{url}\n{branch} · {head}\nDownload updates and fast-forward this clean folder only.")
            if _origin(root,repo) != url:
                raise Refused("Origin changed. Refresh changes.")
            _git(root,"fetch","--no-tags","--no-recurse-submodules","origin",target)
            incoming = _git(root,"rev-parse","FETCH_HEAD")
            if _head(root) != (branch,head) or _files(root)[1]:
                raise Refused("Local state changed during pull. Refresh.")
            if incoming != head:
                _git(root,"merge-base","--is-ancestor",head,incoming)
                _git(root,"merge","--ff-only","--no-overwrite-ignore",incoming)
                folder.editor_revisions.clear()
                folder.agent_originals.clear()
                head = _git(root,"rev-parse","HEAD")
        elif action == "push":
            parent = _git(root,"rev-parse",head+"^")
            if len(_git(root,"rev-list","--parents","-1",head).split()) != 2:
                raise Refused("Use Git directly to push a merge commit.")
            detail = _git(root,"show","--no-ext-diff","--no-textconv","--format=fuller",head)
            _approve(folder,"Push one commit to GitHub",_review(folder, repo, branch, head, f"{url} · {target} · expected parent {parent}") + detail)
            remote = _git(root,"ls-remote","--refs",url,target).split()
            if not remote:
                heads = _git(root,"ls-remote","--heads",url).splitlines()
                if not any(line.startswith(parent+"\t") for line in heads):
                    raise Refused("Publish a new branch from a commit already on GitHub.")
                _approve(folder,"Create remote branch and push",_review(folder, repo, branch, head, f"{url} · new branch {branch}") + detail)
            elif remote[0] != parent:
                raise Refused("GitHub must be exactly one commit behind. Refresh and reconcile changes in Git.")
            if _head(root) != (branch,head) or _origin(root,repo) != url:
                raise Refused("Branch or origin changed during review.")
            _git(root,"push","--no-follow-tags","--recurse-submodules=no",url,head+":"+target)
        files, dirty = _files(root)
        branches = _git(root,"for-each-ref","--format=%(refname:strip=2)","refs/heads/").splitlines()
        return dict(head=head,branch=branch,files=files,dirty=dirty,
                    branches=[name for name in branches if BRANCH.fullmatch(name)],**extra)
