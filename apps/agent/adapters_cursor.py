import subprocess, os, tempfile, pathlib

def _mac_open_with_cursor(target_path: str) -> None:
    # Use macOS 'open' to send a path to Cursor app
    subprocess.run(['open', '-a', 'Cursor', target_path], check=False)

def open_path(target_path: str) -> dict:
    p = pathlib.Path(target_path).expanduser().resolve()
    if not p.exists():
        return {"ok": False, "error": f"Path not found: {p}"}
    _mac_open_with_cursor(str(p))
    return {"ok": True, "opened": str(p)}

def apply_unified_diff(repo_root: str, patch_text: str) -> dict:
    # Apply patch via 'git apply' in repo_root
    root = pathlib.Path(repo_root).expanduser().resolve()
    if not root.exists():
        return {"ok": False, "error": f"Repo root not found: {root}"}
    # Create a temp patch file
    with tempfile.NamedTemporaryFile('w', suffix='.patch', delete=False) as tf:
        tf.write(patch_text)
        tf.flush()
        patch_path = tf.name
    try:
        proc = subprocess.run(['git', 'apply', patch_path], cwd=str(root), capture_output=True, text=True)
        if proc.returncode != 0:
            return {"ok": False, "error": proc.stderr.strip() or proc.stdout.strip(), "stdout": proc.stdout, "stderr": proc.stderr}
        return {"ok": True, "applied": True}
    finally:
        try:
            os.remove(patch_path)
        except Exception:
            pass
