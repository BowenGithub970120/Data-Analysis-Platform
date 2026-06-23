# 统一启动脚本（PowerShell）
# 所有服务已合并到 Python 后端端口 8002

$Root = Split-Path $PSScriptRoot -Parent
Set-Location $Root

Write-Host ""
Write-Host "╔══════════════════════════════════════════╗" -ForegroundColor Cyan
Write-Host "║   数据分析平台 - 统一启动脚本           ║" -ForegroundColor Cyan
Write-Host "║   所有服务已合并到 Python 端口 8002     ║" -ForegroundColor Cyan
Write-Host "╚══════════════════════════════════════════╝" -ForegroundColor Cyan
Write-Host ""

# 检查 Python
if (-not (Get-Command python -ErrorAction SilentlyContinue)) {
    Write-Host "[错误] 未找到 Python，请先安装 Python 3.8+" -ForegroundColor Red
    exit 1
}

# 检查 pnpm
if (-not (Get-Command pnpm -ErrorAction SilentlyContinue)) {
    Write-Host "[错误] 未找到 pnpm，请先安装: npm install -g pnpm" -ForegroundColor Red
    exit 1
}

Write-Host "[1/2] 启动 Python 统一后端 (端口 8002)..." -ForegroundColor Green
Write-Host "      覆盖范围：库存分析 / 日志 / 字典 / 利润 / 市场数据 / 必孚数据"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root'; python backend/start_simple.py 8002" -WindowStyle Normal

Start-Sleep -Seconds 3

Write-Host "[2/2] 启动前端开发服务器..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$Root'; pnpm dev:frontend" -WindowStyle Normal

Write-Host ""
Write-Host "✅ 所有服务已启动：" -ForegroundColor Green
Write-Host "   前端:    http://localhost:5173" -ForegroundColor Yellow
Write-Host "   后端:    http://localhost:8002" -ForegroundColor Yellow
Write-Host "   API文档: http://localhost:8002/docs" -ForegroundColor Yellow
Write-Host ""






























































