@echo off
chcp 65001 >nul
title 牛肉信息系统 - 开发环境

cd /d "%~dp0"
echo ====================================================
echo  牛肉信息系统 开发环境启动脚本
echo  后端: http://127.0.0.1:8002
echo  前端: http://localhost:5173
echo ====================================================
echo.

REM 检查并停止已有的 8002 端口进程
echo [1/3] 检查端口占用...
for /f "tokens=5" %%a in ('netstat -ano ^| findstr "8002" ^| findstr "LISTENING" 2^>nul') do (
    echo      关闭旧的后端进程 (PID: %%a)...
    taskkill /PID %%a /F >nul 2>&1
)

REM 启动后端
echo [2/3] 启动 Python 后端 (端口 8002)...
start "后端-FastAPI" /min cmd /c "cd /d "%~dp0" && python backend/start_simple.py 8002 2>&1"

REM 等待后端就绪
echo      等待后端启动...
timeout /t 8 /nobreak >nul

REM 验证后端启动
netstat -ano | findstr "8002" | findstr "LISTENING" >nul 2>&1
if errorlevel 1 (
    echo [错误] 后端启动失败！请检查 Python 环境和依赖
    pause
    exit /b 1
) else (
    echo      后端启动成功 ✓
)

REM 启动前端
echo [3/3] 启动 Vite 前端 (端口 5173)...
start "前端-Vite" cmd /c "cd /d "%~dp0" && npm run dev 2>&1"

echo.
echo ====================================================
echo  启动完成！浏览器访问: http://localhost:5173
echo  爬虫管理页面: http://localhost:5173/system/crawler-manage
echo  关闭所有窗口即可停止服务
echo ====================================================
echo.

REM 打开浏览器（延迟5秒等前端就绪）
timeout /t 5 /nobreak >nul
start http://localhost:5173

pause
