@echo off
rem ─────────────────────────────────────────────────────────────────────────────
rem  J05 三进程日检 —— Windows 计划任务入口（任务名 ART-J05-Canary，每天 21:00）
rem
rem  为什么需要这个 .cmd 而不是直接把 python 写进 schtasks：
rem  schtasks /Create 没有「起始目录」参数，而 j05_canary_check.py 依赖项目根
rem  解析 data/ docs/ backend/scripts/ 的相对路径。没有 cd，计划任务会从
rem  C:\Windows\System32 起，脚本找不到库，日检会静默失真。
rem
rem  输出：追加到 deliverables\gstack\_evidence\j05-canary.log
rem        看板行追加到 docs\health-log.md 的「## J05 三进程日检」表
rem
rem ── 退出码（计划任务「上次运行结果」直接看这个）────────────────────────────
rem    0    日检健康（全部判据 🟢）
rem    1    日检跑完了，但有判据报警（🟠 / 🔴）—— **设计如此，不是故障**
rem    2    日志目录都建不出来（连痕都留不下）
rem    3    无法进入项目根（pushd 失败）
rem    9009 python 解释器没找到（cmd 的系统错误码，原样透传）
rem
rem  关键：python 的退出码**必须原样透传**给计划任务。以前这一版在 python 之后
rem  直接 popd/endlocal，cmd 会拿最后一条内部命令的 ERRORLEVEL 收尾，python 的
rem  1（判据报警）被吞成 0 —— 于是在任务历史里「成功」，实际上队列已经亮黄灯。
rem  ⚠ 本文件必须是 **CRLF** 行尾。实测：LF-only 版本被计划任务拉起时 cmd 静默
rem  什么都不做（LastTaskResult=0、日志目录没建、python 没起来），看起来「任务
rem  成功」实际一次都没跑。改完本文件请确认行尾是 CRLF。
rem ─────────────────────────────────────────────────────────────────────────────
setlocal

rem %~dp0 = 本 .cmd 所在目录（backend\scripts\），向上两级 = 项目根
pushd "%~dp0..\.." || (echo [FATAL] cannot cd to project root & exit /b 3)
set "PYTHONPATH=%CD%"
rem 强制 UTF-8 输出：不设的话 python 会跟着 cmd 的代码页走（本机 936/GBK），
rem 日志里中文会变成乱码 —— 日检日志是给人读的，乱码等于没留痕。
set "PYTHONIOENCODING=utf-8"

rem ── 日志目录：由 .cmd 自己建，不能依赖「有人手工先 mkdir」─────────────────
rem 计划任务跑在无人值守场景，第一次跑就是没人看着的 —— 目录不存在时 >> 重定向
rem 会直接失败，日志连文件都不会产生，整件事变成黑箱。
set "LOGDIR=%CD%\deliverables\gstack\_evidence"
set "LOGFILE=%LOGDIR%\j05-canary.log"
if not exist "%LOGDIR%" mkdir "%LOGDIR%"
if not exist "%LOGDIR%" (
  echo [FATAL] cannot create log dir %LOGDIR%
  popd
  endlocal
  exit /b 2
)

rem ↓ 改成你机器上真正跑项目的 python.exe（本项目是 C:\ML\.venv；
rem   托管版 python 的 apscheduler 是 3.11.2，虽然本次已修 jobstores=None 的崩溃，
rem   仍建议用项目 venv 保持与生产一致）
set "PY=C:\ML\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=python"

rem ── 失败路径也必须留痕 ──────────────────────────────────────────────────────
rem 哪怕 python 根本没起来（解释器丢了 / 导入炸了 / 被杀），下面这两条标记行
rem 也会进日志：有 START 没 END = 进程被中途干掉；两条都有但 rc!=0 = 跑完报警。
rem 标记行**只用 ASCII**：%date% 在中文区域设置下带「周六」这种本地字符，cmd 会
rem 按 GBK 写进日志、而 python 那半段是 UTF-8 —— 一个文件两种编码，谁也读不了。
rem 取 %date% 前 10 位（2026/09/26）即可，中文本地字符直接切掉。
echo [%date:~0,10% %time%] ==== J05 canary START ==== PY=%PY% >> "%LOGFILE%"
if not exist "%PY%" echo [%date:~0,10% %time%] [WARN] venv python not found, fallback to PATH python >> "%LOGFILE%"

"%PY%" backend\scripts\j05_canary_check.py >> "%LOGFILE%" 2>&1
set "RC=%ERRORLEVEL%"

echo [%date:~0,10% %time%] ==== J05 canary END ==== rc=%RC% >> "%LOGFILE%"

popd
rem 必须写在同一行：`endlocal` 之后 RC 就不存在了，分行写 `exit /b %RC%` 会在
rem 解析时展开成空 → 又变成静悄悄的 0（退出码被吞的第二常见原因）。
endlocal & exit /b %RC%
