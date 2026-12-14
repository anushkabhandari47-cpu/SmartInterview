@echo off
title SmartInterview - Backend (FastAPI)
cd /d "%~dp0"
set "PYTHON_EXE=%~dp0venv\Scripts\python.exe"
if not exist "%PYTHON_EXE%" set "PYTHON_EXE=python"
echo Starting FastAPI Backend on http://127.0.0.1:8000 ...
"%PYTHON_EXE%" -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload --reload-dir app --reload-include main.py
pause
