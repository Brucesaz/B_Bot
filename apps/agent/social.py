import json
import os
import shutil
import subprocess
import urllib.request
from string import Formatter
from typing import Any, Dict, Tuple

from utils_secrets import get_secret
import re as _re


class SafeDict(dict):
    def __missing__(self, key):
        return "{" + key + "}"


def render_template(template: str, data: Dict[str, Any]) -> str:
    # Safe substitution: leave unknown placeholders intact
    return template.format_map(SafeDict(**(data or {})))


def _gh_available() -> bool:
    return bool(shutil.which("gh"))


def _run(cmd: list[str]) -> Tuple[int, str, str]:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def create_github_release_draft(owner: str, repo: str, tag: str, title: str, body: str) -> Dict[str, Any]:
    safe = _re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
    if not safe.match(owner or "") or not safe.match(repo or ""):
        return {"ok": False, "error": "invalid owner/repo"}
    if not _re.compile(r"^[A-Za-z0-9_.\-]{1,120}$").match(tag or ""):
        return {"ok": False, "error": "invalid tag"}
    repo_slug = f"{owner}/{repo}"
    # Prefer gh CLI if available
    if _gh_available():
        # write body to a temp file to avoid shell/special handling
        import tempfile
        with tempfile.NamedTemporaryFile("w", delete=False) as tf:
            tf.write(body or "")
            notes_file = tf.name
        args = [
            "gh", "release", "create", tag,
            "--repo", repo_slug,
            "--draft",
            "--title", title or tag,
            "--notes-file", notes_file
        ]
        code, out, err = _run(args)
        if code == 0:
            return {"ok": True, "url": out, "id": tag, "backend": "gh"}
        # fall through to REST

    # REST fallback using token
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        tok, _ = get_secret("GITHUB_TOKEN")
        token = tok or ""
    if not token:
        return {"ok": False, "error": "Missing GITHUB_TOKEN for REST"}

    url = f"https://api.github.com/repos/{owner}/{repo}/releases"
    payload = {
        "tag_name": tag,
        "name": title or tag,
        "body": body or "",
        "draft": True,
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), method="POST")
    req.add_header("Authorization", f"Bearer {token}")
    req.add_header("Accept", "application/vnd.github+json")
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return {"ok": True, "url": data.get("html_url"), "id": data.get("id"), "backend": "rest"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


