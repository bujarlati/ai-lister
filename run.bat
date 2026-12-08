@echo off
cd /d %~dp0
if not exist .venv (
  uv venv .venv --python 3.12
  uv pip install -r requirements.txt --python .venv
)
if not exist .env copy .env.example .env
start "" http://127.0.0.1:8000
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
