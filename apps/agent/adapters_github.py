import subprocess, pathlib, os, shlex, tempfile, re as _re

def _run(cmd, cwd=None):
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


_SAFE_OWNER_REPO = _re.compile(r"^[A-Za-z0-9_.-]{1,100}$")


def _sanitize_owner_repo(owner: str, repo: str) -> tuple[str, str]:
    o = owner or ""
    r = repo or ""
    if not _SAFE_OWNER_REPO.match(o) or not _SAFE_OWNER_REPO.match(r):
        raise ValueError("invalid owner/repo")
    return o, r

def ensure_repo_local(local_path: str):
    p = pathlib.Path(local_path).expanduser().resolve()
    p.mkdir(parents=True, exist_ok=True)
    if not (p / ".git").exists():
        _run(["git", "init", "-b", "main"], cwd=str(p))
    return str(p)

def gh_auth_status():
    code, out, err = _run(["gh", "auth", "status"])
    return {"ok": code == 0, "stdout": out, "stderr": err}

def create_remote_repo(owner: str, name: str, visibility: str = "private", local_path: str | None = None):
    if local_path:
        ensure_repo_local(local_path)
    owner, name = _sanitize_owner_repo(owner, name)
    vis_flag = "--private" if visibility == "private" else "--public"
    code, out, err = _run(["gh", "repo", "create", f"{owner}/{name}", vis_flag, "--confirm"])
    return {"ok": code == 0, "stdout": out, "stderr": err}

def set_remote_and_push(local_path: str, owner: str, name: str):
    p = pathlib.Path(local_path).expanduser().resolve()
    owner, name = _sanitize_owner_repo(owner, name)
    _run(["git", "add", "-A"], cwd=str(p))
    _run(["git", "commit", "-m", "chore: initial bridge scaffold"], cwd=str(p))
    _run(["git", "remote", "remove", "origin"], cwd=str(p))
    _run(["git", "remote", "add", "origin", f"git@github.com:{owner}/{name}.git"], cwd=str(p))
    code, out, err = _run(["git", "push", "-u", "origin", "main"], cwd=str(p))
    return {"ok": code == 0, "stdout": out, "stderr": err}

def create_branch(local_path: str, name: str):
    p = pathlib.Path(local_path).expanduser().resolve()
    code, out, err = _run(["git", "checkout", "-b", name], cwd=str(p))
    return {"ok": code == 0, "stdout": out, "stderr": err}

def commit_patch(local_path: str, message: str = "feat: apply patch"):
    p = pathlib.Path(local_path).expanduser().resolve()
    _run(["git", "add", "-A"], cwd=str(p))
    code, out, err = _run(["git", "commit", "-m", message], cwd=str(p))
    return {"ok": code == 0, "stdout": out, "stderr": err}

def push_branch(local_path: str, branch: str):
    p = pathlib.Path(local_path).expanduser().resolve()
    code, out, err = _run(["git", "push", "-u", "origin", branch], cwd=str(p))
    return {"ok": code == 0, "stdout": out, "stderr": err}

def open_pr(owner: str, repo: str, title: str, body: str, base: str = "main", head: str | None = None, draft: bool = True):
    owner, repo = _sanitize_owner_repo(owner, repo)
    repo_slug = f"{owner}/{repo}"
    args = ["gh", "pr", "create", "--repo", repo_slug, "--title", title, "--body", body, "--base", base]
    if head:
        args += ["--head", head]
    if draft:
        args.append("--draft")
    code, out, err = _run(args)
    return {"ok": code == 0, "stdout": out, "stderr": err}


def create_draft_release(owner: str, repo: str, tag: str, title: str, notes: str):
    owner, repo = _sanitize_owner_repo(owner, repo)
    repo_slug = f"{owner}/{repo}"
    args = [
        "gh", "release", "create", tag,
        "--repo", repo_slug,
        "--draft",
        "--title", title,
        "--notes", notes or ""
    ]
    code, out, err = _run(args)
    return {"ok": code == 0, "stdout": out, "stderr": err}


def add_label_to_pr(owner: str, repo: str, pr: str, label: str):
    owner, repo = _sanitize_owner_repo(owner, repo)
    repo_slug = f"{owner}/{repo}"
    args = ["gh", "pr", "edit", pr, "--repo", repo_slug, "--add-label", label]
    code, out, err = _run(args)
    return {"ok": code == 0, "stdout": out, "stderr": err}


def comment_on_pr(owner: str, repo: str, pr: str, body: str):
    owner, repo = _sanitize_owner_repo(owner, repo)
    repo_slug = f"{owner}/{repo}"
    args = ["gh", "pr", "comment", pr, "--repo", repo_slug, "-b", body]
    code, out, err = _run(args)
    return {"ok": code == 0, "stdout": out, "stderr": err}


# Spec-compliant helper names
def add_label(owner: str, repo: str, pr_number: int, label: str):
    return add_label_to_pr(owner, repo, str(pr_number), label)


def comment(owner: str, repo: str, pr_number: int, body: str):
    return comment_on_pr(owner, repo, str(pr_number), body)
