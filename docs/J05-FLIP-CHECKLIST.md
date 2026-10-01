# J05 三进程 Flip 执行清单（OS 窗口用）

> 配套：`docs/J05-THREE-PROCESS-SOP.md`（原理）/ `docs/PHASE2-4-PROGRESS.md`（门禁边界）状态：**pre-flight 已全绿（2026-09-28）**，只差你的 OS 动作。flip 本身必须你来做：管理员跑 `setup_j05_tasks.cmd` + 输账号密码（S4U）。我无法代跑。

## 0. 切前（你的机器，非沙箱）

- [ ] 确认 OneDrive 备份新鲜：`python backend/scripts/db_snapshot.py --tag pre-j05-flip` （或确认上次快照 < 24h，`GET /health` 的 `backup` 字段 = ok）
- [ ] 记录当前 `all` 进程端口占用：`netstat -ano | findstr 8002`

## 1. 停 all（切前必须）

- 停掉正在跑的 `all` 模式（dev server / 计划任务 / 终端 Ctrl+C），释放 8002。

## 2. 注册三任务（管理员 PowerShell 或资源管理器右键"以管理员身份运行"）

```
cd C:\Users\Scarcity\Desktop\Data-analysis\backend\scripts
setup_j05_tasks.cmd
```

- 按提示输入运行账号（如 `Scarcity`）与密码（S4U 用，**不落盘**）。
- API 任务 = `ONLOGON`（Interactive，开发时前台看日志）；scheduler / worker = `ONSTART`（S4U，7×24 不依赖锁屏）。

## 3. 启动（建议顺序）

任务计划程序 → 三个 `ART-J05-*` 逐个「运行」（或等登录/开机触发）。

- 推荐顺序：**scheduler → worker → api**（api 最后，避免调度先跑而 worker 没起来）。

## 4. 验证（逐项，缺一不可）

- [ ] `GET /health` → `features.process_role` 三角色分别 `api` / `scheduler` / `worker`。
- [ ] worker 日志首行有 `启动自愈：恢复 N 条超期 claimed 作业`。
- [ ] scheduler 日志有 `[OK] 调度进程已启动`；到点有 job 触发（看 `scheduler.db::worker_jobs`）。
- [ ] 并发认领无重复（J05 验收：100×10 并发 0 重复，已有负对照）。
- [ ] 连续观察 1 个采集周期（默认 02:00 全量），确认 `cattle_global` 正常写入。

## 5. 回滚（出问题立刻）

- 任务计划程序停用 + 删除三个 `ART-J05-*` 任务。
- 任意进程设回 `PROCESS_ROLE=all`（默认即 all），重启 all-in-one。
- `process_role` 非法值自动降级 `all`，回滚近零风险。

## ⚠️ 已踩过的坑（照搬，别重蹈）

- `.cmd` 必须 **CRLF**（已确认 4 个均 CRLF、无 `\r\r\n` 畸形）。
- `LogonType=Interactive` 锁屏不跑且不报错 → 看日志 `START` / `[OK]` 标记判活，别只看退出码。
- Windows **SIGTERM 不触发** → worker 靠启动自愈 `recover_stale`（已加，worker_main.py:110）。

## pre-flight 已验证项（2026-09-28，沙箱）

- ✅ 4 个 `.cmd` 均 CRLF、无双回车。
- ✅ `recover_stale` 已接 worker 启动（worker_main.py:110）。
- ✅ 三入口 api_main / scheduler_main / worker_main 均存在且可导入。
- ✅ 解释器 `C:/ML/.venv/Scripts/python.exe` 存在。
- ✅ `PROCESS_ROLE` 门控正确：api_main:66+75 仍起 uvicorn 但跳过 lifespan 调度；lifespan:80 `should_start_scheduler_in_api` 门控 `engine.start()`；scheduler/worker 不绑端口。
- ⚠️ OneDrive 备份目录沙箱不可见 → **切前请在你机器确认 `backup=ok`**（A 已于历史会话完成）。
