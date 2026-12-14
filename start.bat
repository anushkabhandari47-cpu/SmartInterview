@echo off
title SmartInterview Launcher
cls
echo ======================================================================
echo          Starting SmartInterview (Backend + Frontend)
echo ======================================================================
echo.

cd /d "%~dp0"

echo [*] Starting FastAPI Backend on http://127.0.0.1:8000 ...
start "SmartInterview - Backend" run_backend.bat

echo [*] Starting Vite Frontend on http://localhost:5173 ...
start "SmartInterview - Frontend" run_frontend.bat

echo.
echo [*] Waiting for services to initialize...
timeout /t 4 /nobreak >nul

echo [*] Opening SmartInterview in default browser...
start http://localhost:5173/

echo.
echo ======================================================================
echo SmartInterview is now running!
echo.
echo   Frontend (Vite Dev Server):  http://localhost:5173/
echo   Integrated App (FastAPI):    http://127.0.0.1:8000/
echo   API Interactive Docs:        http://127.0.0.1:8000/docs
echo.
echo Keep both the Backend and Frontend terminal windows open.
echo ======================================================================
pause
