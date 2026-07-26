# SQLite 数据库定时备份 — Windows 任务计划脚本
# ====================================================
#
# 用法（以管理员身份运行 PowerShell）:
#
#   # 安装每日凌晨 2:00 备份任务（备份所有 .db）
#   .\deploy\schedule-backup.ps1 --all
#
#   # 安装每日凌晨 2:00 备份任务（仅备份核心库）
#   .\deploy\schedule-backup.ps1
#
#   # 卸载任务
#   .\deploy\schedule-backup.ps1 --uninstall
#
#   # 查看任务状态
#   .\deploy\schedule-backup.ps1 --status
#
# 任务名称: DataAnalysis-SQLite-Backup
# 执行时间: 每日凌晨 2:00
# 执行脚本: scripts/backup_sqlite.py
# 日志输出: logs/backup.log

param(
    [switch]$All,          # 备份所有 .db 文件
    [switch]$Uninstall,    # 卸载任务
    [switch]$Status,       # 查看任务状态
    [int]$Retention = 7    # 备份保留天数
)

$ErrorActionPreference = "Stop"
$TaskName = "DataAnalysis-SQLite-Backup"
$ProjectRoot = (Get-Item $PSScriptRoot).Parent.FullName
$PythonScript = Join-Path $ProjectRoot "scripts\backup_sqlite.py"
$LogDir = Join-Path $ProjectRoot "logs"

# ── 确保日志目录存在 ──
if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
    Write-Host "[OK] 创建日志目录: $LogDir"
}

# ── 查找 Python 可执行文件 ──
function Find-Python {
    # 1) 优先使用项目虚拟环境
    $venvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
    if (Test-Path $venvPython) {
        return $venvPython
    }

    # 2) 尝试系统 Python
    $systemPython = Get-Command python -ErrorAction SilentlyContinue
    if ($systemPython) {
        return $systemPython.Source
    }

    # 3) 尝试 py launcher
    $pyLauncher = Get-Command py -ErrorAction SilentlyContinue
    if ($pyLauncher) {
        return $pyLauncher.Source
    }

    throw "未找到 Python。请安装 Python 或激活虚拟环境后重试。"
}

# ── 卸载任务 ──
if ($Uninstall) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existing) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "[OK] 已卸载任务: $TaskName"
    } else {
        Write-Host "[INFO] 任务不存在: $TaskName"
    }
    exit 0
}

# ── 查看状态 ──
if ($Status) {
    $existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($existing) {
        $info = Get-ScheduledTaskInfo -TaskName $TaskName
        Write-Host "任务名称 : $TaskName"
        Write-Host "状态     : $($existing.State)"
        Write-Host "上次运行 : $($info.LastRunTime)"
        Write-Host "下次运行 : $($info.NextRunTime)"
        Write-Host "上次结果 : $($info.LastTaskResult)"
    } else {
        Write-Host "[INFO] 任务不存在: $TaskName"
    }
    exit 0
}

# ── 安装任务 ──

# 检查是否已存在
$existing = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
if ($existing) {
    Write-Host "[WARN] 任务已存在，先卸载旧任务..."
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
}

$pythonExe = Find-Python
Write-Host "[OK] Python: $pythonExe"

# 构建命令行参数
$arguments = @(
    "`"$PythonScript`"",
    "--retention", $Retention
)
if ($All) {
    $arguments += "--all"
}
$argumentString = $arguments -join " "

# 构建日志重定向（PowerShell 方式）
$logFile = Join-Path $LogDir "backup.log"
$actionScript = @"
`$logFile = '$logFile'
`$timestamp = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
Add-Content -Path `$logFile -Value "`$timestamp [INFO] 备份任务开始"
try {
    & '$pythonExe' $argumentString 2>&1 | Out-File -Append -FilePath `$logFile -Encoding utf8
    `$exitCode = `$LASTEXITCODE
    `$endTime = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Add-Content -Path `$logFile -Value "`$endTime [INFO] 备份任务完成 (exit code: `$exitCode)"
} catch {
    `$endTime = Get-Date -Format 'yyyy-MM-dd HH:mm:ss'
    Add-Content -Path `$logFile -Value "`$endTime [ERROR] 备份任务异常: `$_"
    exit 1
}
"@

# 创建任务操作
$action = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -Command `"$actionScript`""

# 创建触发器: 每日凌晨 2:00
$trigger = New-ScheduledTaskTrigger -Daily -At "02:00:00"

# 创建任务设置（允许错过的时间在 1 小时内补运行）
$settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 15) `
    -MultipleInstances IgnoreNew

# 注册任务（以当前用户身份运行）
$principal = New-ScheduledTaskPrincipal -UserId $env:USERNAME -LogonType Interactive -RunLevel Limited

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Description "每日凌晨 2:00 自动备份 SQLite 数据库" `
    -Force | Out-Null

Write-Host "[OK] 任务已注册: $TaskName"
Write-Host "      执行时间: 每日凌晨 2:00"
Write-Host "      日志文件: $logFile"
Write-Host "      保留天数: $Retention"
if ($All) {
    Write-Host "      备份范围: 所有 .db 文件"
} else {
    Write-Host "      备份范围: 核心数据库"
}
Write-Host ""
Write-Host "  提示: 运行 '.\deploy\schedule-backup.ps1 --status' 查看任务状态"
Write-Host "  提示: 运行 '.\deploy\schedule-backup.ps1 --uninstall' 卸载任务"
Write-Host ""
Write-Host "  # 在任务计划程序中手动查看: taskschd.msc"
