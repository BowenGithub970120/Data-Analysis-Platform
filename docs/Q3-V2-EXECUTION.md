# Q3 — fetch_state v1→v2：执行手册（与代码现状对齐版）

**日期**：2026-09-28（脚手架对齐） **作者**：软件架构师 agent **配套**：`deliverables/gstack/q3-v2-migration-plan-2026-09-26.md`（原准备包，本文档修正其"改造本体未执行"的过时结论）

---

## 0. 重要更正：原准备包结论已过时

原 `q3-v2-migration-plan-2026-09-26.md` 写"改造本体未执行"。**本次核查代码后确认：代码骨架已大幅超前**，原结论不再成立。真实的剩余工作不是"从零改造 2-3 人日"，而是：

1. **R1（部署）**：把已存在的 `0002_fetch_state_v2.sql` 迁移应用到线上库（建 `fetch_state_v2` 表）。
2. **R2（行为切换 · 真正的风险点）**：让 adapter 真正去**读** v2 来网关增量，而不只是把 v2 当副本书签写。
3. **R3（验证）**：按 §5 七步逐 adapter 对拍 + 观察一次定时触发。

> 原准备包的键映射表（§3）、字段映射（§3.2）、逐文件清单（§4）仍然有效，可直接引用，不必重复。

---

## 1. 已确认完成（2026-09-28 核查）

| 项 | 证据 | 状态 |
| --- | --- | --- |
| v2 公共层 `state_store.py` 完整 | `resolve_window` / `migrate_fetch_state` / `write_fetch_state_v2` / `get_last_window` / `is_completed` / `read_last_data_date` 全在 | ✅ |
| 写路径已接入 adapter | 20 个 adapter 调 `write_fetch_state_v2` + 启动期 `migrate_fetch_state` | ✅ |
| 建表迁移文件已就位 | `backend/src/db/migrations/cattle_global/<db>/0002_fetch_state_v2.sql` 覆盖 11 个库（argentina/brazil/climate/new_zealand/fao/canada/europe/uruguay/australia/comtrade/usa） | ✅ |
| 迁移运行器可发现 | `db/migrations/runner.py:74` `MIGRATIONS_ROOT` 扫描 `src/db/migrations` → 0002 会被 discover | ✅ |
| 读路径已接入（局部） | `climate_adapter.py` / `new_zealand_adapter.py` / `remaining_sources.py` 已用 `get_last_window`/`is_completed`/`read_last_data_date` | ⚠️ 仅 3 个 |

**关键缺口**：20 个 adapter 里只有 3 个真正**读** v2；其余 17 个只是写副本书签，增量语义仍由"按需重抓 + row_hash 幂等"承担，**未切换到 v2 窗口语义**。这正是 R2 要做的。

---

## 2. 真正剩余的工作（按风险排序）

### R1 · 应用迁移（低风险，约 0.5 人日）— ✅ 已完成（2026-09-28 傍晚）

执行记录：

- 预备份：`db_snapshot.py --source data/cattle_global --target deliverables/gstack/_backups/r1-2026-09-28 --tag pre-r1-fetch-state-v2`（18 库 / 1.6GB，落 `db_backup_20260928-183948_*`）。
- dry-run：11 个源均显示 `已应用1 / 待应用1 / 问题0`（无并存版本权威冲突）。
- `--apply`：10/11 干净建表；**cattle_australia 例外**——其 `fetch_state_v2` 早已被旧实现建成**漂移 schema**（`report_id INTEGER` + `source DEFAULT 'australia_mla'`，canon 是 `report_id TEXT` 无 default）。
  - 处置：DROP 漂移表（前已快照兜底）→ 用 canon `0002` 重建（TEXT report_id）→ `migrate_fetch_state` 从 v1 重迁（原 141 行旧残 → 规范 3 行）。**这正是迁移框架要抓的 schema 漂移，未盲 baseline（否则记账说谎）。**
- 收尾：对全部 11 库跑 `migrate_fetch_state`（v2 空则拷 v1，幂等）；验证 11/11 `v2=Y / 0002_accounted=Y`，行数已填充（comtrade 4084、uruguay 53、usa 36 …）。
- 副作用：`migrate_fetch_state` 对未知 `slice_key`（如 `daily`/`2018|01|export|01022110`/`v2`）打 INFO 级"兜底追加型"日志——属预期，R2 读侧切换时逐源裁决，不影响当前。
- 验证：`sqlite3 <db> ".tables"` 出现 `fetch_state_v2`；28 个 UoW/jobs 测试全过（UoW 改动零回归）。

> R1 是 R2 的前置：迁移应用前 v2 写入全是空转；现在 v2 表存在且有书签数据，R2 读侧切换即可接管增量语义。

### R2 · 读侧行为切换（高风险，约 1.5–2.5 人日，需你在场）

逐 adapter 把"增量边界来源"改为读 `fetch_state_v2`。**但 17 个目标并非都适合 `is_completed→skip`**——14 个是"故意全量重抓+幂等"设计，硬 skip 会停更。逐源接入点、键、陷阱见 **`docs/Q3-R2-CHECKLIST.md`**（已按 3 波排程，可直接勾）。

- **Wave 1（3 个）**：`comtrade` / `eurostat_agri` / `fas_gats` —— 现读 v1 `_slice_done`，直接换成 `is_completed`（注意 eurostat_agri 的 TTL、fas_gats 的 slice_key 须编码进 report_id）。
- **Wave 2（3 个）**：`b3_beef_stocks` / `grain_futures` / `canada_slaughter` —— 现用 `SELECT MAX(date)` 续拉，把探针替换为 `get_last_window`/`read_last_data_date` 推导起点（**不要 skip**）。
- **Wave 3（危险变体）**：`brazil_secex` / `argentina_mag` / `uruguay` 等单一 report_id 覆盖多维循环者，须编码复合键或保持全量刷新；`uruguay` 因写入恒 `completed=0` 需先修写入侧。
- 通用铁律：读函数收 `conn`、写函数收 `db_path`；必须传与写入侧相同的 source 字面量；**绝不改 `state_store.py` 语义**；每 adapter 独立 commit，回滚 = 删读调用。
- **数据风险**：窗口解析错了 = 漏抓/重复抓。每个 adapter 改完必须过 §5 对拍，不可批量提交。

### R3 · 验证（随 R2 每 adapter 进行）

见 §5。

---

## 3. §5 对拍验收协议（每 adapter 七步，缺一不可）

1. **备份**：`python backend/scripts/db_snapshot.py --tag q3-<adapter>` → `ART_DB_BACKUP_DIR`（OneDrive）。
2. **快照**：改前记录 `fetch_state` / `fetch_state_v2` 全表 + 各数据表 `max(date)`/行数。
3. **改代码**（R2 读侧切换）+ 单测（slice→窗口解析器表驱动）。
4. **试跑**：`python -m backend.src.apps.crawler.cattle_global --sources <该源>`。
5. **对拍**：改后各表 `max(date)`/行数 **≥** 改前（增量只许前进）；v1→v2 行数一致。
6. **回归**：该 adapter 测试 + `pytest backend/tests/test_worker_jobs.py` 全绿。
7. **观察一次定时触发**后再做下一个 adapter。

---

## 4. 回滚

- 代码：每 adapter 一个独立 commit，revert 单文件即回退到"只写 v2 书签"状态（v1 表未动）。
- 数据：`fetch_state` 原表保留未 DROP；最坏用 A 备份恢复该库。
- 状态自检：`SELECT dataset, COUNT(*) FROM fetch_state WHERE updated_at > 改造时刻 GROUP BY 1` 出现新写入 = 该 adapter 没切干净。

---

## 5. 决策点（需你拍板）

- `report_id = dataset` 仍是默认建议（uruguay 类 `= dataset + "#" + sheet`），最终决定权在你。
- 阶段二 5 个硬阻塞源（eurostat_comext / eurostat_herds / uruguay / canada / canada_slaughter）走**全量刷新**语义，不在阶段一窗口内碰。
- 建议 R1 先行（低风险、可今天做），R2 排连续窗口亲做。

---

> 本手册由软件架构师 agent 生成；关键裁决请工程负责人复核。
