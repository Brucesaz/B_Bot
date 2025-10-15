# B_Bot — Dev Bridge (Clean Bundle)
This is a clean bundle with a FastAPI agent and a Next.js console (fixed).

## Run
Terminal A:
```bash
cd apps/agent
python3 -m pip install -U uv
uv pip install -r requirements.txt
uvicorn main:app --reload --port 3112
```

Terminal B:
```bash
cd apps/web
npm install
npm run dev -- --port 3111
```
