@echo off
title BeefInfo System - Dev Env

cd /d "%~dp0"
echo ====================================================
echo  BeefInfo System - Development Startup
echo  Backend: http://127.0.0.1:8002
echo  Frontend: http://localhost:5173
echo ====================================================
echo.

REM Kill existing port 8002
echo [1/3] Checking port 8002...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr "8002" ^| findstr "LISTENING" 2^>nul') do (
    echo      Killing old backend process PID: %%a
    taskkill /PID %%a /F >nul 2>&1
)

REM Start backend
echo [2/3] Starting Python backend on port 8002...
start "Backend-FastAPI" /min cmd /c "cd /d %~dp0 && python backend/start_simple.py 8002 2>&1"

echo      Waiting for backend...
timeout /t 8 /nobreak >nul

netstat -ano | findstr "8002" | findstr "LISTENING" >nul 2>&1
if errorlevel 1 (
    echo [FAIL] Backend failed to start! Check Python env and deps.
    pause
    exit /b 1
) else (
    echo      Backend started OK
)

REM Start frontend
echo [3/3] Starting Vite frontend on port 5173...
start "Frontend-Vite" cmd /c "cd /d %~dp0 && npm run dev 2>&1"

echo.
echo ====================================================
echo  Done! Browser: http://localhost:5173
echo  Close all windows to stop services
echo ====================================================
echo.

timeout /t 5 /nobreak >nul
start http://localhost:5173

pause
