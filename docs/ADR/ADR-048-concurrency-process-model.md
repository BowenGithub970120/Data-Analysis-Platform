# ADR-048: 并发与进程模型 —— 激活三进程拆分，保持单写者纪律

## Status

Proposed

> **与既有规划的关系**：本 ADR 属 2026-09-28 演进层规划。2026-09-25 架构蓝图曾预留 ADR-035~046（035=连接模型 / 036=迁移建表 / 037=UoW 等），该批从未落盘；其中连接模型已由 D01-D04 实现、UoW 已由 H01 实现。本 ADR 使用 048 编号，**不侵占 035–046 保留段**，聚焦"已造好的三进程拆分如何落地运维"这一尚未决的下一步。

## Context

默认 `PROCESS_ROLE=all` 单进程同时跑 API + 调度器，爆炸半径 = 全站；采集爬虫与 API 抢同一写者/事件循环。三进程脚手架（api/scheduler/worker，J05）已造好并通过并发认领实证（100 作业/10 进程 0 重复 + 负对照），但**尚未切换**（待 owner OS 动作：拍板 LogonType + SOP 起三进程）。Windows 下 SIGTERM 不触发，已用 `recover_stale` 启动自愈兜底。

## Decision

1. **执行 J05 切换**：按 `release-j05-three-process-2026-09-26.md` 的 SOP 起三进程，拍板巡检任务 LogonType（Interactive=锁屏不跑，必要时 S4U）；7 天 canary 观察（`j05_canary_check.py` + `ART-J05-Canary`）。
2. **保持单写者纪律**：SQLite 真相源不变；worker 仍走原子认领（BEGIN IMMEDIATE 单事务）+ 唯一约束幂等键。连接模型已支撑 threaded 读 / 单写者串行化。
3. **自愈前置**：worker/scheduler 启动必先 `recover_stale()`，硬杀孤儿由启动自愈回收，不依赖信号。

## Consequences

- **更易**：爆炸半径从全站降到单进程；API 不再被采集抖动拖累；并发认领已证伪验证过。
- **更难**：多一个进程 = 多一套部署/观测/日志聚合；Windows 计划任务坑（CRLF、退出码吞没、LogonType）需持续警惕。
- **放弃**：单进程"一键 `python -m backend.main`"的极简部署；换来可独立扩缩的三进程。
- **可逆性**：通过 `PROCESS_ROLE` 环境变量或 compose profile 回退 `all` 单进程，秒级可逆。
- **前置依赖**：Phase 1 可观测性就绪后切换更稳（见 ADR-038）——但若 canary 机制已够，可先切后补。
