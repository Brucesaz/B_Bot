#!/usr/bin/env bash
set -euo pipefail

echo "== Python & uv =="
python3 -V || true
uv -V || { echo "uv not found. Install with: python3 -m pip install -U uv"; exit 1; }

echo "== Install agent deps =="
cd "$(dirname "$0")/../apps/agent"
uv pip install -r requirements.txt

echo "== Import sanity =="
uv run python - <<'PY'
import fastapi, uvicorn
print("fastapi:", fastapi.__version__)
print("uvicorn:", uvicorn.__version__)
PY

echo "== Node & npm =="
cd ../web
node -v || { echo "Node is required. Install Node 18+."; exit 1; }
npm -v || { echo "npm not found."; exit 1; }

echo "== Install web deps =="
npm install

echo "== TypeScript check =="
npx -y tsc --noEmit

echo "== Dev server smoke (build the dev server) =="
npm run build || { echo "Next.js build failed. See errors above."; exit 1; }

echo "All checks passed ✅"
