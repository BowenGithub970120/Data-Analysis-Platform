# J05 三进程切换 SOP（API / Scheduler / Worker）

> 状态：**已就绪，待你排 OS 窗口执行最终 flip** 关联：ADR-048（并发与进程模型）、`backend/src/shared/core/process_role.py`、Phase 0 收口项前置依赖：**A 已完成**（85 库已离盘备份到 OneDrive，`/health` 的 `backup` 字段 = ok）—— 切换前请确认备份新鲜。

## 1. 为什么切

当前默认 `PROCESS_ROLE=all`：API 进程内同时跑调度器。问题：

- 调度器与 API 同进程，API 重启 = 调度中断；进程崩溃 = 两者同灭。
- 爬虫 worker 与调度同进程，锁竞争/自愈无隔离。
- 无法独立伸缩（如 worker 多开、API 零停机重启）。

三进程拆分（`api` / `scheduler` / `worker`）已造好未切换。`process_role.py` 已支持四种角色，非法值响亮降级到 `all`。

## 2. LogonType 决策矩阵（你拍板）

| 选项 | 行为 | 优点 | 风险 |
| --- | --- | --- | --- |
| `Interactive`（仅登录时） | 用户登录且**未锁屏**才跑 | 最简单，用当前桌面会话 | **锁屏/注销即静默停跑**（无错误、无日志）—— 自动化变半残 ⚠️ |
| `S4U`（无论是否登录，指定用户） | 用你的账号凭据后台跑 | 24/7 不依赖锁屏；推荐 scheduler/worker | 需输入密码；改密码后任务失效需重设 |
| `SYSTEM` | 本地系统账号跑 | 不需密码、最稳 | 网络/云盘（如 OneDrive）访问受限；权限过大 |

**推荐**：`api` 用 `Interactive`（你开发时就前台看日志）；`scheduler` + `worker` 用 `S4U`（7×24 采集不依赖锁屏）。 **判定口诀**：看日志有无 `START` 标记 —— 没有 = 脚本没起来（无论 rc 是 255 还是 0 都不健康）；有 = 当天 rc 即健康度。

## 3. 切换前检查（pre-flight）

- [ ] A 完成：OneDrive 备份存在且 `/health` 的 `backup=ok`（首次快照 `db_backup_20260928-153756_first`）。
- [ ] `backend/scripts/launch_api.cmd` / `launch_scheduler.cmd` / `launch_worker.cmd` 均为 **CRLF**（LF 版 schtasks 会静默空跑）。
- [ ] `.cmd` 里 `PYTHON_PATH` 与 `.env.local` 的 `PYTHON_PATH` 一致（当前 `C:/ML/.venv/Scripts/python.exe`）。
- [ ] `scheduler_main.py` / `worker_main.py` 入口可导入（已确认存在）。
- [ ] worker 启动自愈 `recover_stale` 已就位（`worker_main.py` 启动时跑一次，补偿崩溃孤儿）。

## 4. Flip 步骤

1. **停当前 all 进程**：停掉正在跑的 `all` 模式（dev server / 进程）。
2. **注册三任务**（管理员 PowerShell）：
   ```
   backend\scripts\setup_j05_tasks.cmd
   ```
   按提示选 `S4U` 并输入你的账号密码（scheduler/worker）；api 选 `Interactive`。
3. **启动**：在任务计划程序逐个 `运行`，或等触发时间。
4. **验证**（见第 6 节）。

## 5. 回滚（出问题立刻回）

- 任务计划程序停用并删除三个 J05 任务。
- 任意进程设回 `PROCESS_ROLE=all`（默认即 all）。
- 重启 all-in-one（原 dev 方式）。
- 因 `process_role` 非法值自动降级 `all`，回滚几乎零风险。

## 6. 验证清单

- [ ] `GET /health` 的 `features.process_role` 在三个进程分别显示 `api`/`scheduler`/`worker`。
- [ ] worker 日志首行有 `recover_stale` 执行记录（补偿孤儿）。
- [ ] scheduler 日志有 `START` 标记，且到点有 job 触发（看 `scheduler.db::worker_jobs`）。
- [ ] 并发认领无重复（J05 验收：100×10 并发 0 重复，已有负对照）。
- [ ] 连续观察 1 个采集周期（默认 02:00 全量），确认 `cattle_global` 正常写入。

## 7. Windows 计划任务坑（已踩过，照搬）

- `.cmd` 必须 **CRLF**：LF 版 `ResultCode=0` 却静默空跑（无输出无日志）。
- 退出码会被吞两次：①python 后立刻 `set RC=%ERRORLEVEL%`；②`endlocal` 与 `exit /b %RC%` **同一行**。
- `LogonType=Interactive` 锁屏不跑且不报错 → 看日志 `START` 标记判活。
- Windows **SIGTERM 处理器实测不触发** → worker 必须有启动自愈（已加）；别指望优雅退出。
- Git Bash 的 `cmd //c x.cmd` 会起交互式 cmd 而非执行；验证用「直接跑目标 python + 读退出码」。

## 8. 文件清单

- `backend/scripts/launch_api.cmd` —— `PROCESS_ROLE=api` 启动 `api_main.py`
- `backend/scripts/launch_scheduler.cmd` —— `PROCESS_ROLE=scheduler` 启动 `scheduler_main.py`
- `backend/scripts/launch_worker.cmd` —— `PROCESS_ROLE=worker` 启动 `worker_main.py`
- `backend/scripts/setup_j05_tasks.cmd` —— 注册三个计划任务（含 S4U/Interactive 选项）
