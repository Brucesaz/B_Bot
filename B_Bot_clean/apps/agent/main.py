from fastapi import FastAPI, WebSocket, WebSocketDisconnect, BackgroundTasks, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio, json, os, pathlib, subprocess, tempfile

app = FastAPI(title="B_Bot Agent")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TaskCreate(BaseModel):
    instruction: str
    repo: str | None = None
    branch: str | None = None

class ApplyPatchPayload(BaseModel):
    repo_root: str
    patch: str

class ProposePatchPayload(BaseModel):
    repo_root: str
    instruction: str

class RunTestsPayload(BaseModel):
    kind: str
    cwd: str

class CreateRepoPayload(BaseModel):
    owner: str
    name: str
    visibility: str = "private"
    local_path: str

class PushInitialPayload(BaseModel):
    owner: str
    name: str
    local_path: str

class OpenPrPayload(BaseModel):
    owner: str
    name: str
    title: str
    body: str = ""
    base: str = "main"
    head: str | None = None
    local_path: str | None = None
    create_branch_name: str | None = None
    commit_message: str = "feat: apply patch"

subscribers: set[WebSocket] = set()

@app.post("/api/tasks")
async def create_task(payload: TaskCreate, background_tasks: BackgroundTasks):
    task_id = "tsk_" + os.urandom(4).hex()
    await _broadcast({"type":"task.created","id":task_id,"instruction":payload.instruction})
    background_tasks.add_task(_run_task, task_id)
    return {"id": task_id}

@app.websocket("/ws/events")
async def ws_events(ws: WebSocket):
    await ws.accept()
    subscribers.add(ws)
    try:
        while True:
            await ws.receive_text()
    except WebSocketDisconnect:
        subscribers.discard(ws)

async def _broadcast(event: dict):
    dead = []
    for ws in list(subscribers):
        try:
            await ws.send_text(json.dumps(event))
        except Exception:
            dead.append(ws)
    for d in dead:
        subscribers.discard(d)

async def _run_task(task_id: str):
    for i, msg in enumerate(["Planning approach...", "Gathering context...", "Acting...", "Delivering..."], 1):
        await asyncio.sleep(0.1)
        await _broadcast({"type":"task.event","id":task_id,"step":i,"msg":msg})
    await _broadcast({"type":"task.complete","id":task_id})

# Cursor adapter (macOS open + git apply)
def _mac_open_with_cursor(target_path: str) -> None:
    subprocess.run(["open","-a","Cursor",target_path], check=False)

@app.post("/api/cursor/open")
def cursor_open(path: str = Query(...)):
    p = pathlib.Path(path).expanduser().resolve()
    if not p.exists():
        return {"ok": False, "error": f"Path not found: {p}"}
    _mac_open_with_cursor(str(p))
    return {"ok": True, "opened": str(p)}

@app.post("/api/cursor/apply_patch")
def cursor_apply_patch(payload: ApplyPatchPayload):
    root = pathlib.Path(payload.repo_root).expanduser().resolve()
    if not root.exists():
        return {"ok": False, "error": f"Repo root not found: {root}"}
    with tempfile.NamedTemporaryFile("w", suffix=".patch", delete=False) as tf:
        tf.write(payload.patch)
        tf.flush()
        patch_path = tf.name
    try:
        proc = subprocess.run(["git","apply",patch_path], cwd=str(root), capture_output=True, text=True)
        if proc.returncode != 0:
            return {"ok": False, "error": proc.stderr or proc.stdout}
        return {"ok": True, "applied": True}
    finally:
        try: os.remove(patch_path)
        except: pass

# Simple patch proposer (fallback only)
@app.post("/api/patch/propose")
def propose_patch(payload: ProposePatchPayload):
    readme = pathlib.Path(payload.repo_root).expanduser().resolve() / "README.md"
    content = (readme.read_text(encoding="utf-8") if readme.exists() else "# B_Bot\n")
    content += f"\n\n## Bridge Task\nInstruction: {payload.instruction}\n"
    diff = []
    diff.append(f"diff --git a/README.md b/README.md")
    diff.append("index e69de29..0000000 100644")
    diff.append("--- a/README.md")
    diff.append("+++ b/README.md")
    new_lines = content.splitlines()
    diff.append(f"@@ -0,0 +0,{len(new_lines)} @@")
    for line in new_lines:
        diff.append("+" + line)
    return {"ok": True, "patch": "\n".join(diff) + "\n", "note": "fallback"}

# Basic test runner
@app.post("/api/tests/run")
def tests_run(payload: RunTestsPayload):
    cmds = {
        "pytest": ["pytest","-q"],
        "jest": ["npm","test","--silent"],
        "xcodebuild": ["xcodebuild","test","-scheme","App","-destination","platform=iOS Simulator,name=iPhone 15"]
    }
    if payload.kind not in cmds:
        return {"ok": False, "error": f"Unsupported test kind: {payload.kind}"}
    try:
        proc = subprocess.run(cmds[payload.kind], cwd=payload.cwd, capture_output=True, text=True, timeout=120)
        return {"ok": proc.returncode == 0, "exit_code": proc.returncode, "stdout": proc.stdout[-20000:], "stderr": proc.stderr[-20000:]}
    except FileNotFoundError:
        return {"ok": False, "error": f"Runner not found for {payload.kind}."}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": f"{payload.kind} timed out"}

# Minimal GitHub (CLI) endpoints (no-op placeholders for clean bundle)
@app.get("/api/github/auth_status")
def github_auth_status():
    return {"ok": True, "note": "gh integration can be enabled in full bundle"}

@app.post("/api/github/create_repo")
def github_create_repo(payload: CreateRepoPayload):
    return {"ok": True, "note": "stub"}

@app.post("/api/github/push_initial")
def github_push_initial(payload: PushInitialPayload):
    return {"ok": True, "note": "stub"}

@app.post("/api/github/open_pr")
def github_open_pr(payload: OpenPrPayload):
    return {"ok": True, "note": "stub"}

@app.get("/api/health")
def health():
    return {"ok": True}
