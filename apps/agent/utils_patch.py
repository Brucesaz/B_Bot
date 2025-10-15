import os, pathlib, subprocess, tempfile, json, datetime
from typing import Optional

def _file_to_unified_diff(path: pathlib.Path, new_content: str) -> str:
    """Create a minimal unified diff for a single file change (create or modify)."""
    path = path.resolve()
    header_old = f"a/{path.name}"
    header_new = f"b/{path.name}"
    old_content = path.read_text(encoding='utf-8') if path.exists() else ''
    # naive line diff
    old_lines = old_content.splitlines()
    new_lines = new_content.splitlines()
    # Simple strategy: replace whole file
    diff = []
    diff.append(f"diff --git {header_old} {header_new}")
    diff.append("index e69de29..0000000 100644")
    diff.append(f"--- {header_old}")
    diff.append(f"+++ {header_new}")
    diff.append(f"@@ -0,{len(old_lines)} +0,{len(new_lines)} @@")
    for line in new_lines:
        diff.append("+" + line)
    return "\n".join(diff) + "\n"

def fallback_generate_patch(repo_root: str, instruction: str) -> dict:
    """Deterministic, offline patch: appends a 'Bridge Task' section to README.md."""
    root = pathlib.Path(repo_root).expanduser().resolve()
    readme = root / "README.md"
    stamp = datetime.datetime.utcnow().isoformat()
    section = ("\n\n## Bridge Task\n"
               f"Instruction: {instruction}\n\n"
               f"Generated at: {stamp}Z\n")
    content = (readme.read_text(encoding='utf-8') if readme.exists() else "# B_Bot\n") + section
    diff = _file_to_unified_diff(readme, content)
    return {"ok": True, "patch": diff, "note": "Fallback generator used"}

def run_tests(kind: str, cwd: str) -> dict:
    kind = (kind or '').lower()
    cmds = {
        'pytest': ['pytest', '-q'],
        'jest': ['npm', 'test', '--silent'],
        'xcodebuild': ['xcodebuild', 'test', '-scheme', 'App', '-destination', 'platform=iOS Simulator,name=iPhone 15']
    }
    if kind not in cmds:
        return {"ok": False, "error": f"Unsupported test kind: {kind}"}
    try:
        proc = subprocess.run(cmds[kind], cwd=cwd, capture_output=True, text=True, timeout=120)
        return {
            "ok": proc.returncode == 0,
            "exit_code": proc.returncode,
            "stdout": proc.stdout[-20000:],  # cap
            "stderr": proc.stderr[-20000:],
        }
    except FileNotFoundError:
        return {"ok": False, "error": f"Runner not found for {kind}. Install it or adjust your project."}
    except subprocess.TimeoutExpired as e:
        return {"ok": False, "error": f"{kind} timed out", "stdout": e.stdout or '', "stderr": e.stderr or ''}
