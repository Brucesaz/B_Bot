# B_Bot — Full Bundle (GitHub + Cursor + Deploy)

This bundle includes:
- Agent (FastAPI) with endpoints for Cursor, Patch, Tests, GitHub (via gh CLI), macOS Deploy.
- Web console (Next.js) with panels: Quick Task, Cursor Controls, Patch Proposer, GitHub, Deploy.
- Self-check script.

## Quick Start
Terminal A — Agent
```bash
cd apps/agent
python3 -m pip install -U uv
uv pip install -r requirements.txt
uv run uvicorn main:app --reload --port 3112
```

Terminal B — Web
```bash
cd apps/web
npm install
npm run dev -- --port 3111
```

## GitHub (one-time)
```bash
brew install gh
gh auth login     # choose GitHub.com, SSH, device code is easy
```

## Self-check
```bash
./scripts/self_check.sh
```
