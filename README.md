# Dev Bridge — Cursor ↔ GPT‑5 (Starter Monorepo)

Local-first dev assistant that connects Cursor with GPT‑5 Thinking to plan, code, test, and open PRs.

## Apps
- `apps/agent` — FastAPI backend + tool adapters.
- `apps/web` — Next.js web console.
- `apps/mac` — SwiftUI menu bar app.

## Quickstart (Dev)
```bash
# 0) prerequisites
# macOS: Xcode installed; brew, Python 3.11, Node 20, pnpm
brew install uv || pipx install uv || python3 -m pip install -U uv

# 1) backend
cd apps/agent
uv pip install -r requirements.txt
uvicorn main:app --reload --port 3112

# 2) web UI (in another terminal)
cd ../../apps/web
pnpm i
pnpm dev --port 3111

# 3) mac app
# open Xcode project in apps/mac and run
```

### Environment
Copy `.env.example` to `.env` in repo root and fill values as needed.

## Cursor Integration
The Agent exposes:
- `POST /api/cursor/open?path=~/code/B_Bot` — opens a file or folder in Cursor (macOS).
- `POST /api/cursor/apply_patch` with JSON `{ repo_root, patch }` — applies a unified diff via `git apply`.

In the Web Console, use **Cursor Controls** to trigger these actions.

## Patch Proposer
Endpoint: `POST /api/patch/propose` with JSON `{ repo_root, instruction }`.
- If `OPENAI_API_KEY` is set, uses OpenAI (`gpt-5-thinking`) to generate a **unified diff**.
- Otherwise, uses a fallback generator that appends a 'Bridge Task' section to `README.md`.

## Test Runner
Endpoint: `POST /api/tests/run` with JSON `{ kind: 'pytest'|'jest'|'xcodebuild', cwd }`.
Streams are captured and returned as JSON (basic). Make sure the runner/tooling is installed in `cwd`.

## GitHub Integration
This project uses the **GitHub CLI (`gh`)** for repo and PR operations.
1) Authenticate once: `gh auth login` (choose SSH recommended).
2) From the Web console:
   - **Auth status** → verify login.
   - **Create repo** → creates `owner/name` on GitHub.
   - **Push initial** → sets `origin` and pushes local `main`.
   - **Open PR (draft)** → creates a draft PR (`bridge/initial-pr`).

## macOS Launch Agents
Files in `infra/macos/` let you run the bot at login:
```bash
mkdir -p ~/Library/LaunchAgents
cp infra/macos/com.bbot.*.plist ~/Library/LaunchAgents/
launchctl load ~/Library/LaunchAgents/com.bbot.agent.plist
launchctl load ~/Library/LaunchAgents/com.bbot.web.plist
```
Adjust the scripts to your actual path (they assume `~/code/B_Bot`).


## One-click Deploy (macOS)
In the web console, use **Deploy on this Mac** to:
- Update paths in `infra/macos/start_*.sh` to your repo location
- Copy `.plist` files into `~/Library/LaunchAgents`
- Load them with `launchctl`

If `launchctl` isn't available (non-macOS), the call will return an error.

## Bridge note
Initial sync.

## How to run

Agent: cd apps/agent && ./.venv/bin/python -m uvicorn main:app --port 3112
Web:   cd apps/web && npm run dev -- --port 3111
