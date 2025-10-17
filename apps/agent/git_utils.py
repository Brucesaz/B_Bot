import os
import pathlib
import re
import shutil
import subprocess
import tempfile
from typing import Tuple, Dict, Any
import re as _re


def _run(cmd: list[str], cwd: str) -> Tuple[int, str, str]:
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def _validate_repo_root(repo_root: str) -> str:
    root = str(pathlib.Path(repo_root).expanduser().resolve())
    if not os.path.isdir(root):
        raise ValueError("invalid repo path")
    if not os.path.isdir(os.path.join(root, ".git")):
        raise ValueError("not a git repo")
    return root


_SAFE_REF = _re.compile(r"^(?!-)[A-Za-z0-9._\-/]{1,120}$")


def _validate_branch(name: str) -> None:
    if not _SAFE_REF.match(name or ""):
        raise ValueError("invalid branch name")
    if any(x in name for x in ["..", " ", ":", "~", "^", "?", "*", "[", "]"]):
        raise ValueError("invalid branch name")


def ensure_branch(repo_root: str, branch: str) -> dict:
    try:
        _validate_branch(branch)
        root = _validate_repo_root(repo_root)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
    # Does branch exist locally?
    code, out, err = _run(["git", "rev-parse", "--verify", f"refs/heads/{branch}"], cwd=root)
    if code == 0:
        code2, out2, err2 = _run(["git", "checkout", branch], cwd=root)
        return {"ok": code2 == 0, "stdout": out2, "stderr": err2}
    # Create new branch from current HEAD
    code3, out3, err3 = _run(["git", "checkout", "-b", branch], cwd=root)
    return {"ok": code3 == 0, "stdout": out3, "stderr": err3}


def apply_unified_diff(repo_root: str, diff_text: str) -> dict:
    try:
        root = _validate_repo_root(repo_root)
    except ValueError as e:
        return {"ok": False, "error": str(e)}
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
        return {"ok": False, "skipped": True, "reason": "pytest not found"}


def run_best_effort_tests(repo_root: str) -> Dict[str, Any]:
    """Run pytest if tests/ exists; run npm test if package.json exists and npm present.
    Does not raise; returns overall tests_passed boolean and per-runner details.
    """
    root = str(pathlib.Path(repo_root).expanduser().resolve())
    details = []
    executed_any = False
    all_ok = True

    # pytest
    if (pathlib.Path(root) / "tests").exists():
        executed_any = True
        try:
            code, out, err = _run(["pytest", "-q"], cwd=root)
            ok = (code == 0)
            all_ok = all_ok and ok
            details.append({"runner": "pytest", "ok": ok, "exit_code": code, "stdout": out, "stderr": err})
        except FileNotFoundError:
            all_ok = False
            details.append({"runner": "pytest", "ok": False, "skipped": True, "reason": "pytest not found"})

    # npm test
    if (pathlib.Path(root) / "package.json").exists():
        if shutil.which("npm"):
            executed_any = True
            try:
                code, out, err = _run(["npm", "test", "--silent"], cwd=root)
                ok = (code == 0)
                all_ok = all_ok and ok
                details.append({"runner": "npm", "ok": ok, "exit_code": code, "stdout": out, "stderr": err})
            except FileNotFoundError:
                all_ok = False
                details.append({"runner": "npm", "ok": False, "skipped": True, "reason": "npm not found"})
        else:
            all_ok = False
            details.append({"runner": "npm", "ok": False, "skipped": True, "reason": "npm not found"})

    if not executed_any:
        # No applicable runners found ⇒ tests_passed = False per spec
        all_ok = False

    return {"tests_passed": all_ok, "details": details}


def commit_all(local_path: str, message: str = "feat: one-click patch") -> dict:
    root = str(pathlib.Path(local_path).expanduser().resolve())
    _run(["git", "add", "-A"], cwd=root)
    code, out, err = _run(["git", "commit", "-m", message], cwd=root)
    return {"ok": code == 0, "stdout": out, "stderr": err}


def revert_branch(repo_root: str, branch: str) -> Dict[str, Any]:
    """Best-effort revert of a feature branch locally and remotely.
    - checkout main (if fails, attempt to detach)
    - delete local branch -D (ignore if missing)
    - push delete to origin (ignore if remote missing)
    Always returns a structured result; callers decide whether to treat as error.
    """
    root = str(pathlib.Path(repo_root).expanduser().resolve())
    results: Dict[str, Any] = {"steps": []}
    if not (pathlib.Path(root) / ".git").exists():
        return {"ok": False, "error": "Not a Git repository"}

    code, out, err = _run(["git", "checkout", "main"], cwd=root)
    results["steps"].append({"step": "checkout_main", "ok": code == 0, "stdout": out, "stderr": err})
    if code != 0:
        # Try checkout previous branch, then detach
        code2, out2, err2 = _run(["git", "checkout", "-"], cwd=root)
        results["steps"].append({"step": "checkout_prev", "ok": code2 == 0, "stdout": out2, "stderr": err2})
        if code2 != 0:
            code3, out3, err3 = _run(["git", "checkout", "--detach"], cwd=root)
            results["steps"].append({"step": "detach", "ok": code3 == 0, "stdout": out3, "stderr": err3})

    code, out, err = _run(["git", "branch", "-D", branch], cwd=root)
    results["steps"].append({"step": "delete_local", "ok": code == 0, "stdout": out, "stderr": err})

    code, out, err = _run(["git", "push", "origin", f":{branch}"], cwd=root)
    results["steps"].append({"step": "delete_remote", "ok": code == 0, "stdout": out, "stderr": err})

    results["ok"] = True
    return results


