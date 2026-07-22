# 注册 logs-api.js 为 Windows 开机自启任务
# 以管理员身份在 PowerShell 中运行此脚本

$taskName = 'ArtLogsApi'
$nodePath = (Get-Command node).Source
$scriptPath = 'C:\Users\Scarcity\Desktop\Data-analysis\server\logs-api.js'
$workDir = 'C:\Users\Scarcity\Desktop\Data-analysis\server'
$logFile = 'C:\Users\Scarcity\Desktop\Data-analysis\server\logs-api.log'

# 删除已有任务（如果存在）
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false -ErrorAction SilentlyContinue

# 创建动作：node logs-api.js，输出重定向到日志文件
$action = New-ScheduledTaskAction `
    -Execute 'cmd.exe' `
    -Argument "/c node `"$scriptPath`" >> `"$logFile`" 2>&1" `
    -WorkingDirectory $workDir

# 触发器：系统启动时
$trigger = New-ScheduledTaskTrigger -AtStartup

# 设置：以最高权限运行，无论是否登录都运行
$settings = New-ScheduledTaskSettingsSet `
    -ExecutionTimeLimit 0 `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -StartWhenAvailable

$principal = New-ScheduledTaskPrincipal `
    -UserId $env:USERNAME `
    -LogonType Interactive `
    -RunLevel Highest

# 注册任务
Register-ScheduledTask `
    -TaskName $taskName `
    -Action $action `
    -Trigger $trigger `
    -Settings $settings `
    -Principal $principal `
    -Description 'Art Supabase Pro - 日志API服务 (端口8889)'

Write-Host "✅ 任务已注册: $taskName"
Write-Host "📋 查看任务: Get-ScheduledTask -TaskName '$taskName'"
Write-Host "▶️  立即启动: Start-ScheduledTask -TaskName '$taskName'"
Write-Host "⏹️  停止任务: Stop-ScheduledTask -TaskName '$taskName'"
Write-Host "🗑️  删除任务: Unregister-ScheduledTask -TaskName '$taskName' -Confirm:`$false"






























































