# Cattle Global daily freshness scan - Windows Task Scheduler wrapper (SRE 2026-09-02)
# Usage: powershell -ExecutionPolicy Bypass -File scripts\freshness_scan_daily.ps1
# Exit code: 0=OK, 1=CRIT(scan found stale/missing), 2=script error.
# Log appended to data\cattle_global\freshness_scan_daily.log

$ErrorActionPreference = "Continue"
$root = "C:\Users\Scarcity\Desktop\Data-analysis"
Set-Location $root

# Use the project-interpreter (WorkBuddy-managed). Replace with venv path if deployed elsewhere.
$py = "C:\Users\Scarcity\.workbuddy\binaries\python\versions\3.13.12\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

$logDir = Join-Path $root "data\cattle_global"
$logFile = Join-Path $logDir "freshness_scan_daily.log"
$ts = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

# 统一用 Add-Content -Encoding UTF8 写日志。不要用 *>>（Windows PowerShell 5.1 对重定向默认写 UTF-16LE，
# 而 Add-Content 默认写 ANSI/GBK，会把同一日志写成混合编码、无法被标准工具解析）。
$env:PYTHONIOENCODING = "utf-8"
try {
    $scanOut = (& $py -m backend.src.apps.crawler.cattle_global.scripts.freshness_scan 2>&1 | Out-String).TrimEnd("`r", "`n")
    $code = $LASTEXITCODE
    if ($null -eq $code) { $code = 2 }
    if ($scanOut) { Add-Content -Path $logFile -Value $scanOut -Encoding UTF8 }
} catch {
    $code = 2
    Add-Content -Path $logFile -Value "$ts [PS_ERROR] $($_.Exception.Message)" -Encoding UTF8
}

Add-Content -Path $logFile -Value "$ts [exit=$code]" -Encoding UTF8
exit $code
