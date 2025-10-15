import os, pathlib, shutil, subprocess, tempfile

def _run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)

def deploy_launch_agents(repo_root: str) -> dict:
    repo = pathlib.Path(repo_root).expanduser().resolve()
    infra = repo / "infra" / "macos"
    if not infra.exists():
        return {"ok": False, "error": f"Infra folder not found: {infra}"}

    # Replace placeholder path in scripts to use the provided repo_root
    for script_name in ["start_agent.sh", "start_web.sh"]:
        sp = infra / script_name
        if sp.exists():
            s = sp.read_text(encoding="utf-8")
            s = s.replace("$HOME/code/B_Bot", str(repo))
            s = s.replace("~/code/B_Bot", str(repo))
            sp.write_text(s, encoding="utf-8")

    launch_agents = pathlib.Path.home() / "Library" / "LaunchAgents"
    launch_agents.mkdir(parents=True, exist_ok=True)

    # Copy plists
    copied = []
    for plist in ["com.bbot.agent.plist", "com.bbot.web.plist"]:
        src = infra / plist
        dest = launch_agents / plist
        if not src.exists():
            return {"ok": False, "error": f"Missing plist: {src}"}
        shutil.copy2(src, dest)
        copied.append(str(dest))

    # Load with launchctl (best-effort; will succeed only on macOS)
    loaded = {}
    for plist in copied:
        r = _run(["launchctl", "load", plist])
        loaded[plist] = {"code": r.returncode, "stdout": r.stdout, "stderr": r.stderr}

    return {"ok": True, "copied": copied, "loaded": loaded}
