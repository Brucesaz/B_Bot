#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
cd "$HOME/code/B_Bot/apps/agent"
uv pip install -r requirements.txt >/tmp/b_bot_agent_deps.log 2>&1 || true
uvicorn main:app --host 127.0.0.1 --port 3112 >>/tmp/b_bot_agent.log 2>&1
