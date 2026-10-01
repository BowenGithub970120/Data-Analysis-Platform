@echo off
setlocal
cd /d C:\Users\Scarcity\Desktop\Data-analysis\backend
set PYTHONPATH=C:\Users\Scarcity\Desktop\Data-analysis\backend
set PROCESS_ROLE=scheduler
"C:\ML\.venv\Scripts\python.exe" scheduler_main.py
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
