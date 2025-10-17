import os
import pathlib
import platform
import shlex
import subprocess
from typing import Optional, Tuple


SERVICE_NAME = "B_Bot"


def _repo_root() -> str:
    here = pathlib.Path(__file__).resolve()
    return str(here.parent.parent.parent)


def _env_path() -> str:
    return os.path.join(_repo_root(), ".env")


def _run(cmd: list[str]) -> Tuple[int, str, str]:
    # No shell=True; arguments are passed as a list; keychain CLI is trusted and path-validated via shlex.which
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def keychain_supported() -> bool:
    return platform.system() == "Darwin" and bool(shlex.which("security"))


def set_secret(key: str, value: str, store: str = "keychain") -> dict:
    store = (store or "").lower()
    if store == "keychain" and keychain_supported():
        # -U updates if exists
        code, out, err = _run(["security", "add-generic-password", "-U", "-a", key, "-s", SERVICE_NAME, "-w", value])
        ok = code == 0
        return {"ok": ok, "backend": "keychain", "stderr": err}
    # fallback to env file
    _set_env_file(key, value)
    os.environ[key] = value
    return {"ok": True, "backend": "env"}


def has_secret(key: str) -> Tuple[bool, Optional[str]]:
    if keychain_supported():
        code, out, err = _run(["security", "find-generic-password", "-a", key, "-s", SERVICE_NAME, "-w"])
        if code == 0 and out:
            return True, "keychain"
    # env var present?
    if os.getenv(key):
        return True, "env"
    # env file entry?
    env = _read_env_file()
    if key in env:
        return True, "env"
    return False, None


def get_secret(key: str) -> Tuple[Optional[str], Optional[str]]:
    if keychain_supported():
        code, out, err = _run(["security", "find-generic-password", "-a", key, "-s", SERVICE_NAME, "-w"])
        if code == 0 and out:
            return out, "keychain"
    val = os.getenv(key)
    if val:
        return val, "env"
    env = _read_env_file()
    if key in env:
        return env[key], "env"
    return None, None


def _read_env_file() -> dict:
    path = _env_path()
    if not os.path.exists(path):
        return {}
    data = {}
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, v = line.split("=", 1)
                data[k.strip()] = v.strip()
    return data


def _set_env_file(key: str, value: str) -> None:
    path = _env_path()
    lines = []
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            lines = f.read().splitlines()
    updated = False
    for i, line in enumerate(lines):
        if line.startswith(f"{key}="):
            lines[i] = f"{key}={value}"
            updated = True
            break
    if not updated:
        lines.append(f"{key}={value}")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))


def load_env_on_start(keys: list[str]) -> None:
    # Populate os.environ for given keys if not present
    for key in keys:
        if os.getenv(key):
            continue
        val, backend = get_secret(key)
        if val:
            os.environ[key] = val

