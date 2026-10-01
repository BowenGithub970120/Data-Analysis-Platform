@echo off
setlocal
cd /d C:\Users\Scarcity\Desktop\Data-analysis\backend
set PYTHONPATH=C:\Users\Scarcity\Desktop\Data-analysis\backend
set PROCESS_ROLE=worker
"C:\ML\.venv\Scripts\python.exe" worker_main.py
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
