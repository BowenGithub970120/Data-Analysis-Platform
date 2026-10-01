# Phase 2–4 启动进度（2026-09-28）

> 配套：`docs/ROADMAP.md`（分期定义）、`docs/ADR/ADR-047~050`（决策）、 `docs/ARCHITECTURE-ASSESSMENT.md`（现状）。本文件记录 Phase 2–4 的**本轮实际落地**与**门禁边界**。

## 一句话结论

Phase 2–4 里**不依赖 owner OS 动作、纯增量可回退**的部分已全部启动并落地； **P2 的读写隔离完整收益**与 **P4 热层迁移**仍门禁于两件 owner 动作（三进程 flip / Q3 本体），以及 P2 压测给出的客观判据。

## 本轮已落地（可回退、无生产影响）

| 项 | 文件 | 对应期/ADR | 说明 |
| --- | --- | --- | --- |
| DATA-CATALOG 扩写 | `backend/scripts/scan_db_catalog.py` → `data/db_catalog.json` | P2-1 / ADR-047 | 新增 `owner_app` / `temperature` / `rw_mode` 三字段 + `by_temperature` 汇总 + `notes`；活库归属显式化 |
| 单写者压测取证 | `backend/scripts/single_writer_stress_test.py` | P2-2 / ADR-047层3判据 | 复制/临时库压测，测 1/4/8/16 并发写者吞吐；清晰复现 SQLite 单写者天花板 |
| CODEOWNERS | `CODEOWNERS`（根） | P3-2 / ADR-049 | 26 app + 兜底 + 脚本规则；本地 `.git` 已存在，评审门零成本生效 |
| 跨 app 契约清单 | `backend/scripts/contract_inventory.py` → `docs/contract-inventory.md` | P3-1 预备 / ADR-049 | 26 app / 66 router / 17 skip 的 `api/` 暴露面基线，作契约测试原材料 |

## 关键口径更正（必须记牢）

> **活库真实约 43 个，不是 85 个。**

- `database/` 下的 41 个 `.db` 全部位于 `database/backups/app/` → 是**定时备份副本**，非活数据。
- `data/db_catalog.json`（由 `scan_db_catalog.py` 生成）已正确排除 `backups/_backups/_tmp`，其 41 条即真实活库（另有 2 个散落活库未纳入）。
- 此前 `db_snapshot.py` 首次全量报"85 库"是把活库与 `database/backups/` 副本一起扫了，**口径错误已在此更正**。真实活数据体量 ≈ 3.18 GB / 488 表 / 8.7M 行。
- 路线图里"data/ 44 + database/ 41 双目录缝"的担忧需重述为：**live vs backup 的分类治理**，而非"两个活库集合"。本 catalog 的 `notes.live_vs_backup` 已写明。

## 门禁边界（仍须 owner 动作）

### 🔴 B · 三进程 flip（J05）—— 门禁 P2 读写隔离完整收益

- 代码/脚本/SOP 已全部就绪（`docs/J05-THREE-PROCESS-SOP.md` + 4 个 CRLF 启动脚本），**但 flip 是你的 OS 动作**（管理员跑 `setup_j05_tasks.cmd` 输账号密码 + 切 `PROCESS_ROLE`）。
- 未 flip 前：单进程内 API/调度/采集仍共享写者，P2"读流量脱离写者后 API P95 下降"的**退出标准无法在生产侧量化**（只能靠 P1 指标看板，看板尚未建）。
- 行动：排 OS 窗口，按 SOP 启三任务。

### 🔴 C · Q3 本体 fetch_state v1→v2 —— 门禁 P4 决策窗口

- 准备包 `q3-v2-migration-plan-2026-09-26.md` 已对齐现行工具（`db_snapshot.py`），但**本体改造需你连续 2-3 人日、有数据风险**，不能代跑。
- 行动：排连续窗口，从 `argentina_mag.py` 试点走通 §5 七步再铺开。

### 🟡 P4 热层迁移 —— 条件触发，本期**不启动**

- 路线图第 91 行硬判据：**P2 压测显示未撞天花板 → 不启动热层**。
- 本轮已交付压测**工具**与**证据**：单写者天花板客观存在（1 写者 ~186k writes/s，16 写者反降至 ~86k/s，写锁串行化），但这是合成负载。
- **决策**仍需：对候选热库（`market_data` / `unified` 等）做**真实写速率画像**，当某库现网写率逼近天花板时才毕业到 Postgres。**当前不盲迁**。

## P2-3（读卸载 CQRS-lite）状态

- 已具备前提（DATA-CATALOG + 连接模型 `threaded` 读连接池）。
- 但"读热点 P95 下降"的验证依赖三进程隔离后的指标对比，**留待 B flip 后**再做，不在本轮。

## 下一步（owner 拍板）

1. **B flip**：管理员跑 `backend/scripts/setup_j05_tasks.cmd`（S4U 输账号密码），按 SOP 启三任务 + 切 `PROCESS_ROLE`。
2. **B 后补 P1 看板**：OTel/Prometheus 指标 + 本地看板（路线图中 P1 动作 2），使 P2 读竞争/P95 可量化。
3. **C 本体**：排 2-3 人日窗口执行 Q3。
4. **P4 决策**：用 `single_writer_stress_test.py` + 真实写速率画像，对候选热库判定是否毕业。

## 可复跑命令

```bash
# 重新生成 DATA-CATALOG（含 owner/温冷/rw 三字段）
python backend/scripts/scan_db_catalog.py

# 单写者天花板取证（默认临时库；--db 复制真实库只读压测）
python backend/scripts/single_writer_stress_test.py --report-json /tmp/stress.json

# 重新生成跨 app 契约清单
python backend/scripts/contract_inventory.py
```
