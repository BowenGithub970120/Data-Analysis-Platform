@echo off
chcp 65001 >nul
title 统一后端启动
echo.
echo ╔══════════════════════════════════════════╗
echo ║   数据分析平台 - 统一启动脚本           ║
echo ║   所有服务已合并到 Python 端口 8002     ║
echo ╚══════════════════════════════════════════╝
echo.
echo [1/2] 启动 Python 统一后端 (端口 8002)...
echo       覆盖范围：库存分析 / 日志 / 字典 / 利润 / 市场数据 / 必孚数据
echo.

cd /d "%~dp0.."

:: 检查 Python
where python >nul 2>&1
if errorlevel 1 (
    echo [错误] 未找到 Python，请先安装 Python 3.8+
    pause
    exit /b 1
)

:: 后台启动 Python 后端
start "Python统一后端:8002" cmd /k "python backend/start_simple.py 8002"

timeout /t 3 /nobreak >nul

echo [2/2] 启动前端开发服务器...
echo.
start "前端Dev服务器" cmd /k "pnpm dev:frontend"

echo.
echo ✅ 所有服务已启动：
echo    前端:    http://localhost:5173
echo    后端:    http://localhost:8002
echo    API文档: http://localhost:8002/docs
echo.
echo 按任意键关闭此窗口（服务在后台继续运行）
pause >nul






























































