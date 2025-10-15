#!/usr/bin/env bash
set -euo pipefail
cd "$HOME/code/B_Bot/apps/web"
npm install >>/tmp/b_bot_web_deps.log 2>&1 || true
npm run start -- --port 3111 >>/tmp/b_bot_web.log 2>&1
