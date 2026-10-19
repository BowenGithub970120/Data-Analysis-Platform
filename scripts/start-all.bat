@echo off
title Unified Backend Startup
echo.
echo ================================================
echo   Data Analysis Platform - Unified Startup
echo   All services merged on Python port 8002
echo ================================================
echo.
echo [1/2] Starting Python unified backend on port 8002...
echo       Coverage: inventory / logs / dict / profit / market / beef
echo.

cd /d "%~dp0.."

where python >nul 2>&1
if errorlevel 1 (
    echo [FAIL] Python not found. Install Python 3.8+ first.
    pause
    exit /b 1
)

start "Python-Backend-8002" cmd /k "python backend/start_simple.py 8002"

timeout /t 3 /nobreak >nul

echo [2/2] Starting frontend dev server...
echo.
start "Frontend-Dev" cmd /k "pnpm dev:frontend"

echo.
echo All services started:
echo    Frontend:    http://localhost:5173
echo    Backend:     http://localhost:8002
echo    API Docs:    http://localhost:8002/docs
echo.
echo Press any key to close this window (services keep running)
pause >nul
