@echo off
setlocal
set "ROOT=C:\Users\Scarcity\Desktop\Data-analysis"
set "PYTHONPATH=%ROOT%"
set "PYTHONIOENCODING=utf-8"
set "PROCESS_ROLE=worker"
set "JOB_BACKEND=db"
set "WORKER_ID=worker-A"
"C:\ML\.venv\Scripts\python.exe" -m backend.worker_main >> "%ROOT%\data\logs\j05_worker.log" 2>&1
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
