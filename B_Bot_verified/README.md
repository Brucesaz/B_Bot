# B_Bot — Verified Bundle

This bundle is built to avoid common path/env pitfalls and includes a self-check script.

## Prereqs
- Python 3.11 (recommended), `uv` (`python3 -m pip install -U uv`), Node 18+
- macOS (for Deploy panel & Cursor open)

## Quick start
Terminal A — Agent:
```bash
cd apps/agent
uv pip install -r requirements.txt
uv run uvicorn main:app --reload --port 3112
```

Terminal B — Web:
```bash
cd apps/web
npm install
npm run dev -- --port 3111
```

## Self-check
```bash
./scripts/self_check.sh
```
