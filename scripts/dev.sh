#!/usr/bin/env bash
set -euo pipefail
echo "Starting Agent (3112) and Web (3111) in tmux panes..."
command -v tmux >/dev/null 2>&1 || { echo "tmux not found. Start processes manually."; exit 0; }
tmux new-session -d -s devbridge "cd apps/agent && uv pip install -r requirements.txt && uvicorn main:app --reload --port 3112"
tmux split-window -h "cd apps/web && pnpm i && pnpm dev --port 3111"
tmux attach -t devbridge
