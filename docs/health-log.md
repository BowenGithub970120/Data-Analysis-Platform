# 健康巡检记录

| 时间             | 结果 | 备份距今 | data 体积 | 问题                                 |
| ---------------- | ---- | -------- | --------- | ------------------------------------ |
| 2026-09-25 19:03 | ✅   | 0.1h     | 4.05 GB   | —                                    |
| 2026-09-25 19:14 | ✅   | 0.3h     | 4.05 GB   | —                                    |
| 2026-09-26 09:32 | ❌   | 14.6h    | 4.06 GB   | 门禁失败：后端规则 (backend_gate.py) |
| 2026-09-26 09:35 | ✅   | 14.7h    | 4.06 GB   | —                                    |
| 2026-09-26 09:42 | ✅   | 14.8h    | 4.06 GB   | —                                    |
| 2026-09-26 09:53 | ✅   | 15.0h    | 4.06 GB   | —                                    |
| 2026-09-26 09:58 | ✅   | 15.0h    | 4.06 GB   | —                                    |
| 2026-09-26 10:38 | ✅   | 15.7h    | 4.06 GB   | —                                    |
| 2026-09-26 11:57 | ✅   | 17.0h    | 4.06 GB   | —                                    |
| 2026-09-26 15:20 | ✅   | 20.4h    | 4.06 GB   | —                                    |
| 2026-09-26 16:27 | ✅   | 0.1h     | 4.06 GB   | —                                    |
| 2026-09-26 17:02 | ✅   | 0.7h     | 4.06 GB   | —                                    |
| 2026-09-26 17:43 | ✅   | 1.4h     | 4.06 GB   | —                                    |

## J05 三进程日检

| 时间 | 结论 | pending/claimed/done/failed | stale claimed | 需处理 |
| --- | --- | --- | --- | --- |
| 2026-09-26 20:51 | 🟠 | 0/0/1/0 | 0 | P1:进程拓扑=api=2 scheduler=2 worker=3; P2:重复进程=api=2 scheduler=2 |
| 2026-09-26 20:56 | 🟠 | 0/0/1/0 | 0 | P1:进程拓扑=api=2 scheduler=2 worker=2; P2:重复进程=api=2 scheduler=2 |
| 2026-09-26 21:07 | 🟠 | 0/0/1/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-09-26 21:50 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-09-26 21:55 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-09-26 21:58 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-09-27 18:57 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=2 scheduler=2 worker=2; P2:重复进程=api=2 scheduler=2 |
| 2026-09-27 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=2 scheduler=2 worker=2; P2:重复进程=api=2 scheduler=2 |
| 2026-09-28 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=4 worker=2; P2:重复进程=api=0 scheduler=4 |
| 2026-09-29 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=4 worker=2; P2:重复进程=api=0 scheduler=4 |
| 2026-10-01 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-03 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=后端规则 |
| 2026-10-05 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=后端规则 |
| 2026-10-08 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=后端规则 |
| 2026-10-09 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=后端规则 |
| 2026-10-10 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=后端规则 |
| 2026-10-11 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-12 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-13 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-14 21:42 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-15 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-16 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-18 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-20 08:25 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0 |
| 2026-10-23 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=数据布局 |
| 2026-10-24 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=数据布局 |
| 2026-10-25 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=数据布局,后端规则; B1:备份新鲜度=无备份 |
| 2026-10-26 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-10-27 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-10-28 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-10-29 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; G1:四道 Python 门禁=后端规则; B1:备份新鲜度=无备份 |
| 2026-11-02 08:29 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-11-05 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-11-07 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-11-08 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-11-09 22:42 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-11-11 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-11-13 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |
| 2026-11-14 21:00 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=0 worker=0; B1:备份新鲜度=无备份 |

## 2026-12-31 00:28 备份回放演练

- 快照目录：`C:\Users\Scarcity\Desktop\ART-db-backups\db_backup_phase0-restore_20261230-232205`
- 快照时刻：2026-12-30T23:22:21
- RPO（快照距今）：1.1 小时

| 库 | 还原耗时(s) | 完整性 | 表数 | 行数比对 |
| --- | --- | --- | --- | --- |
| `data/app/data_sources.db` | 0.00 | ok | 0 | 不一致 |
| `data/cattle_global/cattle_japan.db` | 0.01 | ok | 9 | 一致 |
| `data/app/market_prices.db` | 0.35 | ok | 5 | 一致 |
| 2026-12-31 00:45 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=0 scheduler=2 worker=2; P2:重复进程=api=0 scheduler=2 |
| 2026-12-31 01:06 | 🟠 | 0/0/0/0 | 0 | P1:进程拓扑=api=2 scheduler=2 worker=2; P2:重复进程=api=2 scheduler=2 |

## 2026-12-31 09:38 最小告警脚本首次实跑（ADR-050 决策 4）

- 脚本：`backend/scripts/minimal_alert.py`（`--self-test` 6/6 PASS；只读复用 `j05_canary_check.py --json --no-log` / `health_probe.probe_once` / `db_backup.py --verify`）。
- 本地通知：JSONL 告警日志 + 60min 冷却去重 + 恢复记录 + 可选 `--toast`；证据在桌面 `ART-backups-2026-12-30-phase0/minimal-alert/`。
- 实测：`ALERT｜活跃 1｜本次通知 1` —— `canary:P1` 进程拓扑 `api=0 scheduler=0 worker=0`（三进程切换未执行，属真实状态；非告警脚本缺陷）；`db_backup.py --verify` 通过、备份新鲜度未超 24h；未传 `--target`，进程端点检查按设计跳过。
- 进程掉线端到端验证：`--skip-canary --skip-backup --target http://127.0.0.1:9/health` → `critical process_down` 正确触发（EXIT=1）。
