@echo off
setlocal
set "ROOT=C:\Users\Scarcity\Desktop\Data-analysis"
set "PYTHONPATH=%ROOT%"
set "PYTHONIOENCODING=utf-8"
set "PROCESS_ROLE=api"
set "JOB_BACKEND=db"
"C:\ML\.venv\Scripts\python.exe" -m backend.api_main --host 127.0.0.1 --port 8002 >> "%ROOT%\data\logs\j05_api.log" 2>&1
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
