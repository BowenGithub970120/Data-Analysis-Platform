@echo off
chcp 65001 >nul
echo ============================================================
echo J05 三进程计划任务注册（请右键【以管理员身份运行】）
echo ============================================================
set BACKEND=C:\Users\Scarcity\Desktop\Data-analysis\backend
set SCRIPTS=C:\Users\Scarcity\Desktop\Data-analysis\backend\scripts
set /p USER=输入运行账号(如 Scarcity): 
set /p PASS=输入账号密码(S4U 用, 不落盘): 

echo [1/3] 注册 ART-J05-API (ONLOGON, Interactive)
schtasks /Create /TN "ART-J05-API" /TR "C:\Users\Scarcity\Desktop\Data-analysis\backend\scripts\launch_api.cmd" /SC ONLOGON /RL HIGHEST /F

echo [2/3] 注册 ART-J05-SCHEDULER (ONSTART, S4U)
schtasks /Create /TN "ART-J05-SCHEDULER" /TR "C:\Users\Scarcity\Desktop\Data-analysis\backend\scripts\launch_scheduler.cmd" /SC ONSTART /RU %USER% /RP %PASS% /RL HIGHEST /F

echo [3/3] 注册 ART-J05-WORKER (ONSTART, S4U)
schtasks /Create /TN "ART-J05-WORKER" /TR "C:\Users\Scarcity\Desktop\Data-analysis\backend\scripts\launch_worker.cmd" /SC ONSTART /RU %USER% /RP %PASS% /RL HIGHEST /F

echo 完成。回滚: schtasks /Delete /TN ART-J05-API (及 SCHEDULER/WORKER) /F
pause
