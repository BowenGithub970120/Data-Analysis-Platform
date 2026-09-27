@echo off
setlocal
set "ROOT=C:\Users\Scarcity\Desktop\Data-analysis"
set "PYTHONPATH=%ROOT%"
set "PYTHONIOENCODING=utf-8"
set "PROCESS_ROLE=scheduler"
set "JOB_BACKEND=db"
"C:\ML\.venv\Scripts\python.exe" -m backend.scheduler_main >> "%ROOT%\data\logs\j05_scheduler.log" 2>&1
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
