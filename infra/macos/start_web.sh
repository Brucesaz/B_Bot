#!/usr/bin/env bash
set -euo pipefail
export PATH="/usr/local/bin:/opt/homebrew/bin:$PATH"
cd "$HOME/code/B_Bot/apps/web"
pnpm i >>/tmp/b_bot_web_deps.log 2>&1 || true
pnpm start --port 3111 >>/tmp/b_bot_web.log 2>&1
