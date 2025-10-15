import os, pathlib, shutil, subprocess

def _run(cmd, cwd=None):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)

def deploy_launch_agents(repo_root: str) -> dict:
    repo = pathlib.Path(repo_root).expanduser().resolve()
    infra = repo / "infra" / "macos"
    if not infra.exists():
        return {"ok": False, "error": f"Infra folder not found: {infra}"}
    for script in ["start_agent.sh","start_web.sh"]:
        p = infra / script
        if p.exists():
            s = p.read_text(encoding="utf-8").replace("$HOME/code/B_Bot", str(repo)).replace("~/code/B_Bot", str(repo))
            p.write_text(s, encoding="utf-8")
    la = pathlib.Path.home() / "Library" / "LaunchAgents"
    la.mkdir(parents=True, exist_ok=True)
    copied = []
    for plist in ["com.bbot.agent.plist","com.bbot.web.plist"]:
        src = infra / plist
        dest = la / plist
        if not src.exists():
            return {"ok": False, "error": f"Missing plist: {src}"}
        shutil.copy2(src, dest)
        copied.append(str(dest))
    loaded = {}
    for p in copied:
        r = _run(["launchctl","load",p])
        loaded[p] = {"code": r.returncode, "stdout": r.stdout, "stderr": r.stderr}
    return {"ok": True, "copied": copied, "loaded": loaded}
