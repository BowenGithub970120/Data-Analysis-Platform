@echo off
setlocal
cd /d C:\Users\Scarcity\Desktop\Data-analysis\backend
set PYTHONPATH=C:\Users\Scarcity\Desktop\Data-analysis\backend
set PROCESS_ROLE=api
"C:\ML\.venv\Scripts\python.exe" api_main.py
set RC=%ERRORLEVEL%
endlocal & exit /b %RC%
