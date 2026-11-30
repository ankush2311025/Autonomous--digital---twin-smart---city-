@echo off
cd /d "%~dp0"
echo Starting Multi-Agent Traffic Digital Twin Backend (FastAPI)...
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
pause
