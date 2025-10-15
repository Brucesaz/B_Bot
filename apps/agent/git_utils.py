import os
import pathlib
import re
import subprocess
import tempfile
from typing import Tuple


def _run(cmd: list[str], cwd: str) -> Tuple[int, str, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def ensure_branch(repo_root: str, branch: str) -> dict:
    root = str(pathlib.Path(repo_root).expanduser().resolve())
    # Does branch exist locally?
    code, out, err = _run(["git", "rev-parse", "--verify", f"refs/heads/{branch}"], cwd=root)
    if code == 0:
        code2, out2, err2 = _run(["git", "checkout", branch], cwd=root)
        return {"ok": code2 == 0, "stdout": out2, "stderr": err2}
    # Create new branch from current HEAD
    code3, out3, err3 = _run(["git", "checkout", "-b", branch], cwd=root)
    return {"ok": code3 == 0, "stdout": out3, "stderr": err3}


def apply_unified_diff(repo_root: str, diff_text: str) -> dict:
    root = str(pathlib.Path(repo_root).expanduser().resolve())
    with tempfile.NamedTemporaryFile("w", delete=False, suffix=".patch") as tf:
        tf.write(diff_text)
        patch_path = tf.name
    try:
        code, out, err = _run(["git", "apply", "--whitespace=nowarn", patch_path], cwd=root)
        return {"ok": code == 0, "stdout": out, "stderr": err}
    finally:
        try:
            os.unlink(patch_path)
        except Exception:
            pass


def parse_github_slug(repo_root: str) -> Tuple[str, str] | tuple[None, None]:
    """Return (owner, repo) from origin URL if present, else (None, None)."""
    root = str(pathlib.Path(repo_root).expanduser().resolve())
    code, out, err = _run(["git", "config", "--get", "remote.origin.url"], cwd=root)
    if code != 0:
        return None, None
    url = out.strip()
    # git@github.com:owner/repo.git or https://github.com/owner/repo.git
    m = re.search(r"github\.com[:/](?P<owner>[^/]+)/(?P<repo>[^/.]+)(?:\.git)?$", url)
    if not m:
        return None, None
    return m.group("owner"), m.group("repo")


def run_pytest_if_present(repo_root: str) -> dict:
    root = str(pathlib.Path(repo_root).expanduser().resolve())
    if not (pathlib.Path(root) / "tests").exists():
        return {"ok": True, "skipped": True, "reason": "tests/ not present"}
    try:
        code, out, err = _run(["pytest", "-q"], cwd=root)
        return {"ok": code == 0, "exit_code": code, "stdout": out, "stderr": err}
    except FileNotFoundError:
        # pytest not installed; accept as ok per spec
        return {"ok": True, "skipped": True, "reason": "pytest not found"}


