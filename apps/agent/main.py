from fastapi import FastAPI, WebSocket, WebSocketDisconnect, BackgroundTasks, Query
from fastapi import HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import asyncio, json, os, pathlib
from typing import Any

app = FastAPI(title="Dev Bridge Agent")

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

# naive in-memory broker
subscribers: set[WebSocket] = set()

@app.post("/api/tasks")
async def create_task(payload: TaskCreate, background_tasks: BackgroundTasks):
    task_id = "tsk_" + os.urandom(4).hex()
    event = {"type": "task.created", "id": task_id, "instruction": payload.instruction}
    await _broadcast(event)
    # Plan & run in background
    background_tasks.add_task(_run_task, task_id, payload.dict())
    return {"id": task_id}

@app.websocket("/ws/events")
async def ws_events(ws: WebSocket):
    await ws.accept()
    subscribers.add(ws)
    try:
        while True:
            await ws.receive_text()  # keepalive (client can ignore)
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

async def _run_task(task_id: str, payload: dict):
    # Fake planner/executor loop for MVP
    steps = [
        {"type": "plan", "msg": "Planning approach..."},
        {"type": "context", "msg": "Gathering repo context..."},
        {"type": "act", "msg": "Generating patch (demo) ..."},
        {"type": "deliver", "msg": "Ready to open PR (stub)."},
    ]
    for i, s in enumerate(steps, 1):
        await asyncio.sleep(0.25)
        await _broadcast({"type": "task.event", "id": task_id, "step": i, **s})

    await _broadcast({"type": "task.complete", "id": task_id})


from fastapi import Body
from typing import Optional
from adapters_cursor import open_path, apply_unified_diff

class ApplyPatchPayload(BaseModel):
    repo_root: str | None = None
    repo_name: str | None = None
    patch: str

@app.post("/api/cursor/open")
def cursor_open(path: str = Query(..., description="File or folder path to open in Cursor")):
    return open_path(path)

@app.post("/api/cursor/apply_patch")
def cursor_apply_patch(payload: ApplyPatchPayload):
    if payload.repo_name:
        info = repo_registry.get_repo(payload.repo_name)
        if not info:
            raise HTTPException(status_code=400, detail={"error": "unknown repo_name"})
        root = info["path"]
    else:
        root = payload.repo_root
    return apply_unified_diff(root, payload.patch)


# Repos registry endpoints
class RepoUpsertPayload(BaseModel):
    name: str
    path: str
    owner: str | None = None
    repo: str | None = None
    default_branch: str | None = None
    allow_list: list[str] | None = None


@app.post("/api/repos")
def api_repos_upsert(payload: RepoUpsertPayload):
    repo_registry.upsert_repo(payload.name, payload.path, payload.owner, payload.repo, payload.default_branch, payload.allow_list)
    return {"ok": True}


@app.get("/api/repos")
def api_repos_list():
    return repo_registry.list_repos()


@app.get("/api/repos/{name}")
def api_repos_get(name: str):
    r = repo_registry.get_repo(name)
    if not r:
        raise HTTPException(status_code=404, detail="not found")
    return r



from utils_patch import fallback_generate_patch, run_tests
from utils_llm import is_llm_enabled, propose_patch_with_llm

class ProposePatchPayload(BaseModel):
    repo_root: str
    instruction: str

class RunTestsPayload(BaseModel):
    kind: str
    cwd: str | None = None
    repo_name: str | None = None

@app.post("/api/patch/propose")
def propose_patch(payload: ProposePatchPayload):
    if is_llm_enabled():
        patch = propose_patch_with_llm(payload.repo_root, payload.instruction)
        if patch:
            return {"ok": True, "patch": patch, "note": "LLM-generated"}
    return fallback_generate_patch(payload.repo_root, payload.instruction)

@app.post("/api/tests/run")
def tests_run(payload: RunTestsPayload):
    cwd = payload.cwd
    if payload.repo_name and not cwd:
        info = repo_registry.get_repo(payload.repo_name)
        if not info:
            raise HTTPException(status_code=400, detail={"error": "unknown repo_name"})
        cwd = info["path"]
    res = run_tests(payload.kind, cwd or "")
    try:
        # opportunistically log a job entry for visibility
        job_id = job_store.create_job("tests.run", {"kind": payload.kind, "cwd": payload.cwd})
        run_id = job_store.create_run(job_id)
        job_store.append_event(run_id, "info", f"run {payload.kind}")
        code = res.get("exit_code", 0 if res.get("ok") else 1)
        job_store.append_event(run_id, "info", "completed", {"exit_code": code})
        job_store.finish_run(run_id, "succeeded" if res.get("ok") else "failed")
        job_store.update_job_status(job_id, "succeeded" if res.get("ok") else "failed")
    except Exception:
        pass
    return res



from adapters_github import gh_auth_status, create_remote_repo, set_remote_and_push, create_branch, commit_patch, push_branch, open_pr
from adapters_github import create_draft_release
from social import render_template, create_github_release_draft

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

@app.get("/api/github/auth_status")
def github_auth_status():
    return gh_auth_status()

@app.post("/api/github/create_repo")
def github_create_repo(payload: CreateRepoPayload):
    return create_remote_repo(payload.owner, payload.name, payload.visibility, payload.local_path)

@app.post("/api/github/push_initial")
def github_push_initial(payload: PushInitialPayload):
    return set_remote_and_push(payload.local_path, payload.owner, payload.name)

@app.post("/api/github/open_pr")
def github_open_pr(payload: OpenPrPayload):
    # Optional: create branch, commit, push
    if payload.local_path and payload.create_branch_name:
        create_branch(payload.local_path, payload.create_branch_name)
        commit_patch(payload.local_path, payload.commit_message)
        push_branch(payload.local_path, payload.create_branch_name)
        head = payload.create_branch_name
    else:
        head = payload.head
    return open_pr(payload.owner, payload.name, payload.title, payload.body, payload.base, head, draft=True)



from utils_macos import deploy_launch_agents
from utils_secrets import set_secret as _set_secret, has_secret as _has_secret, load_env_on_start
from repos import get_repo_registry
from notify import notify_slack

class DeployPayload(BaseModel):
    repo_root: str

@app.post("/api/macos/deploy")
def macos_deploy(payload: DeployPayload):
    return deploy_launch_agents(payload.repo_root)


@app.get("/api/health")
def health():
    return {"ok": True}


# Jobs API: SQLite-backed persistence
from jobs import get_job_store, STORE
from scheduler import scheduler_loop, compute_next


class JobCreate(BaseModel):
    kind: str
    payload: dict[str, Any] = {}


job_store = get_job_store()
repo_registry = get_repo_registry()


@app.post("/api/jobs")
def create_job(payload: JobCreate):
    job_id = job_store.create_job(payload.kind, payload.payload)
    # Create a run, append info event, finish run succeeded
    run_id = job_store.create_run(job_id)
    job_store.append_event(run_id, level="info", message="job created", data_dict={"payload": payload.payload})
    job_store.finish_run(run_id, status="succeeded")
    job_store.update_job_status(job_id, status="succeeded")
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: int):
    job = job_store.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return job


@app.get("/api/jobs")
def list_jobs(limit: int = 50, kind: str | None = None):
    try:
        lim = max(1, min(200, int(limit)))
    except Exception:
        lim = 50
    return job_store.list_jobs(limit=lim, kind=kind)


@app.get("/api/runs/{run_id}/tail")
def tail_run_events(run_id: int, limit: int = 200):
    lim = max(1, min(500, int(limit)))
    return job_store.tail_events(run_id, limit=lim)


# Social endpoints
class SocialPreviewPayload(BaseModel):
    template: str
    data: dict[str, Any]


@app.post("/api/social/preview")
def social_preview(payload: SocialPreviewPayload):
    try:
        text = render_template(payload.template, payload.data)
    except Exception as e:
        raise HTTPException(status_code=400, detail={"error": f"template error: {e}"})
    return {"text": text}


class SocialDraftPayload(BaseModel):
    platform: str
    owner: str | None = None
    repo: str | None = None
    tag: str | None = None
    title: str | None = None
    body: str | None = None


@app.post("/api/social/draft")
def social_draft(payload: SocialDraftPayload):
    plat = (payload.platform or '').lower()
    if plat != 'github_release':
        raise HTTPException(status_code=400, detail={"error": "unsupported platform"})

    owner = payload.owner or os.getenv("GITHUB_OWNER") or "brucesaz"
    repo = payload.repo or os.getenv("GITHUB_REPO") or os.path.basename(os.getcwd())
    tag = payload.tag or ("draft-" + os.urandom(4).hex())
    title = payload.title or tag
    body = payload.body or ""

    # Log a job for visibility
    try:
        job_id = job_store.create_job("social_draft", {"platform": plat, "owner": owner, "repo": repo, "tag": tag})
        run_id = job_store.create_run(job_id)
        job_store.append_event(run_id, "info", f"Create draft release {tag}")
    except Exception:
        job_id = None
        run_id = None

    res = create_github_release_draft(owner, repo, tag, title, body)
    if not res.get('ok'):
        if run_id:
            try:
                job_store.append_event(run_id, "error", "draft failed", {"error": res.get('error')})
                job_store.finish_run(run_id, "failed")
                if job_id: job_store.update_job_status(job_id, "failed")
            except Exception:
                pass
        raise HTTPException(status_code=400, detail=res)

    url = res.get('url') or res.get('stdout','').strip()
    if run_id:
        try:
            job_store.append_event(run_id, "info", "draft created", {"url": url})
            job_store.finish_run(run_id, "succeeded")
            if job_id: job_store.update_job_status(job_id, "succeeded")
        except Exception:
            pass
    return {"url": url, "id": tag}


# One-click PR endpoint
from git_utils import ensure_branch, apply_unified_diff, parse_github_slug, run_best_effort_tests, commit_all, revert_branch
from utils_llm import propose_patch_with_llm
import pathlib
import os


class OneClickPrPayload(BaseModel):
    repo_root: str | None = None
    repo_name: str | None = None
    branch: str
    instruction: str | None = None
    diff: str | None = None


@app.post("/api/pr/one_click")
def one_click_pr(payload: OneClickPrPayload):
    if payload.repo_name:
        info = repo_registry.get_repo(payload.repo_name)
        if not info:
            raise HTTPException(status_code=400, detail={"error": "unknown repo_name"})
        root = str(pathlib.Path(info["path"]).expanduser().resolve())
        env_owner = info.get("owner") or os.getenv("GITHUB_OWNER")
        env_repo = info.get("repo") or os.getenv("GITHUB_REPO")
    else:
        root = str(pathlib.Path(payload.repo_root or "").expanduser().resolve())
        env_owner = os.getenv("GITHUB_OWNER")
        env_repo = os.getenv("GITHUB_REPO")

    # Ensure branch
    br = ensure_branch(root, payload.branch)
    if not br.get("ok"):
        raise HTTPException(status_code=400, detail={"stage": "branch", **br})

    # Obtain diff
    diff_text = payload.diff
    if not diff_text:
        # Try LLM (README-focused helper expects README.md text)
        readme_path = pathlib.Path(root) / "README.md"
        readme_text = readme_path.read_text(encoding="utf-8") if readme_path.exists() else ""
        diff_text = propose_patch_with_llm(readme_text, payload.instruction or "Update README")
        if not diff_text:
            # Fallback: tiny README diff
            new_lines = ["# " + (os.path.basename(root) or "Repo"), "", "Automated one-click PR update."]
            header_old = "a/README.md"
            header_new = "b/README.md"
            diff_text = "\n".join([
                f"diff --git {header_old} {header_new}",
                "index e69de29..0000000 100644",
                f"--- {header_old}",
                f"+++ {header_new}",
                f"@@ -0,0 +0,{len(new_lines)} @@",
                *(["+" + l for l in new_lines]),
                "",
            ])

    # Apply diff
    applied = apply_unified_diff(root, diff_text)
    if not applied.get("ok"):
        # Avoid leaking raw stderr; provide stage and generic message
        raise HTTPException(status_code=400, detail={"stage": "apply", "error": applied.get("error") or "apply failed"})

    # Run best-effort tests (pytest or npm); do not fail request on missing runners
    test_summary = run_best_effort_tests(root)
    ok_tests = bool(test_summary.get("tests_passed"))

    # Commit, push, PR
    from adapters_github import push_branch, open_pr

    commit = commit_all(root, "feat: one-click patch")
    if not commit.get("ok"):
        raise HTTPException(status_code=400, detail={"stage": "commit", "error": "commit failed"})

    push = push_branch(root, payload.branch)
    if not push.get("ok"):
        raise HTTPException(status_code=400, detail={"stage": "push", "error": "push failed"})

    owner = env_owner or (parse_github_slug(root)[0] or "brucesaz")
    repo = env_repo or (parse_github_slug(root)[1] or os.path.basename(root))

    pr = open_pr(owner, repo, title="feat: one-click patch", body=payload.instruction or "", base="main", head=payload.branch, draft=True)
    if not pr.get("ok"):
        raise HTTPException(status_code=400, detail={"stage": "pr", "error": "pr create failed"})

    # gh pr create prints URL on stdout when ok
    pr_url = pr.get("stdout", "").strip()
    try:
        job_id = job_store.create_job("pr.one_click", {"repo_root": root, "branch": payload.branch})
        run_id = job_store.create_run(job_id)
        job_store.append_event(run_id, "info", "apply diff")
        job_store.append_event(run_id, "info", "tests", {"summary": test_summary})
        job_store.append_event(run_id, "info", "commit")
        job_store.append_event(run_id, "info", "push")
        job_store.append_event(run_id, "info", "open_pr", {"url": pr_url})
        job_store.finish_run(run_id, "succeeded")
        job_store.update_job_status(job_id, "succeeded")
    except Exception:
        pass
    return {"ok": True, "tests_passed": ok_tests, "pr": pr_url, "branch": payload.branch}


# Pre-merge mark ready
class MarkReadyPayload(BaseModel):
    owner: str | None = None
    repo: str | None = None
    pr_number: int
    summary: str | None = None


@app.post("/api/pr/mark_ready")
def pr_mark_ready(payload: MarkReadyPayload):
    from adapters_github import add_label, comment
    owner = payload.owner or os.getenv("GITHUB_OWNER") or "brucesaz"
    repo = payload.repo or os.getenv("GITHUB_REPO") or os.path.basename(os.getcwd())
    res = add_label(owner, repo, payload.pr_number, "ready")
    if not res.get('ok'):
        raise HTTPException(status_code=400, detail=res)
    if payload.summary:
        comment(owner, repo, payload.pr_number, payload.summary)
    return {"ok": True}


# Scheduler API
class ScheduleCreate(BaseModel):
    name: str
    kind: str
    payload: dict[str, Any]
    rule: str


@app.post("/api/schedule")
def create_schedule(payload: ScheduleCreate):
    sched_id = job_store.create_schedule(payload.name, payload.kind, payload.payload, payload.rule)
    # set next_run_at immediately
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)
    try:
        nxt = compute_next(now, payload.rule, None)
        nxt_iso = nxt.replace(microsecond=0).isoformat().replace("+00:00", "Z")
    except Exception:
        nxt_iso = None
    job_store.update_schedule_times(sched_id, last_run_at=None, next_run_at=nxt_iso)
    return {"schedule_id": sched_id}


@app.get("/api/schedule")
def list_schedule():
    return job_store.list_schedules()


class ScheduleEnable(BaseModel):
    enabled: bool


@app.post("/api/schedule/{sched_id}/enable")
def enable_schedule(sched_id: str, payload: ScheduleEnable):
    job_store.set_schedule_enabled(sched_id, bool(payload.enabled))
    return {"ok": True}


@app.on_event("startup")
async def _startup_scheduler():
    import asyncio
    asyncio.create_task(scheduler_loop())
    # Load secrets on start
    try:
        load_env_on_start(["OPENAI_API_KEY", "GITHUB_TOKEN"])  # extend as needed
    except Exception:
        pass


class SecretSetPayload(BaseModel):
    key: str
    value: str
    store: str | None = "keychain"


@app.post("/api/secrets/set")
def api_secret_set(payload: SecretSetPayload):
    if not payload.key:
        raise HTTPException(status_code=400, detail={"error": "key required"})
    res = _set_secret(payload.key, payload.value, payload.store or "keychain")
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res)
    return {"ok": True, "backend": res.get("backend")}


@app.get("/api/secrets/has/{key}")
def api_secret_has(key: str):
    present, backend = _has_secret(key)
    return {"present": bool(present), "backend": backend}


class RevertBranchPayload(BaseModel):
    repo_root: str
    branch: str


@app.post("/api/git/revert_branch")
def api_revert_branch(payload: RevertBranchPayload):
    root = str(pathlib.Path(payload.repo_root).expanduser().resolve())
    if not os.path.exists(root):
        raise HTTPException(status_code=400, detail={"error": "repo_root does not exist"})
    res = revert_branch(root, payload.branch)
    if not res.get("ok"):
        raise HTTPException(status_code=400, detail=res)
    return {"ok": True, **res}


@app.post("/api/tests/detect")
def api_tests_detect(body: dict):
    root = str(pathlib.Path(body.get("repo_root", "")).expanduser().resolve())
    if not os.path.exists(root):
        raise HTTPException(status_code=400, detail={"error": "repo_root does not exist"})
    import shutil as _sh
    has_pytest = os.path.exists(os.path.join(root, "tests")) or os.path.exists(os.path.join(root, "pyproject.toml"))
    # jest if package.json contains a test script
    has_jest = False
    pkg_path = os.path.join(root, "package.json")
    if os.path.exists(pkg_path):
        try:
            import json as _json
            pkg = _json.loads(open(pkg_path, "r", encoding="utf-8").read())
            scripts = (pkg.get("scripts") or {}) if isinstance(pkg, dict) else {}
            has_jest = bool(scripts.get("test"))
        except Exception:
            has_jest = True  # conservative
    # xcode heuristics
    has_xcode = False
    for entry in os.listdir(root):
        if entry.endswith(".xcodeproj") or entry.endswith(".xcworkspace"):
            has_xcode = True
            break
    return {"pytest": has_pytest, "jest": has_jest, "xcodebuild": has_xcode}
