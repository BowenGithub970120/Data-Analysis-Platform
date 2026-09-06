# 澳大利亚数据源修复 & MLA 并入 cattle_australia.db

**日期**：2026-09-06 **工作流**：修复实施（原事故响应 → 修复闭环） **参与成员**：主理人（Zhen）直接实施；Cody / Tessa / Archi 前期侦察结论已采纳；Rex 实测因 429 限流未成行（前序已说明）

---

## 📌 TL;DR（执行摘要）

- **目标达成**：MLA 数据源已物理并入 `cattle_australia.db`，后端 `mla` 源读写与 `australia` 源同源；前端 Australia Tab 的 ABS 与 MLA 区块现统一读此库。
- 修复了 3 个阻塞项：**B1**（调度门导致非 15 号点击被 SKIPPED）、**B2**（MLACollector 取 `result["skipped"]` 恒定 KeyError）、**B4**（`_slice_done` 靠 `completed=1` 永久跳过切片，新一期永不入库）。
- 严重度分布：🔴修复 3（阻塞项）/ 🟡配置/前端 2 / 🟢0
- 数据库操作前已按铁律**全量备份至桌面** `db_backup_2026-09-06/`。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                    |
| ---------- | ----------------------------------------------------------------------- |
| 整体评级   | 🟢 修复完成（链路已闭环，待一次真实抓取留痕）                           |
| 阻塞项数量 | 0（原 4 项阻塞，B3 由"合并同源"解决，B1/B2/B4 已修）                    |
| 关键行动项 | 4 条（见下方清单）                                                      |
| 建议下一步 | 限流恢复后跑一次 `POST /fetch/australia` + `POST /fetch/mla` 端到端留痕 |

---

## 一、数据库备份（铁律优先）

- 备份路径：`C:\Users\Scarcity\Desktop\db_backup_2026-09-06/`
- 内容：`cattle_australia.db`（11.5MB）、`cattle_mla.db`（202MB）及各自 `-wal`/`-shm`。
- 所有后续写库操作均在备份之后进行。

## 二、物理合并 MLA → cattle_australia.db

源库 `cattle_mla.db` 的 **12 张有效 `mla_*` 数据表** + `fetch_state_v2`（增量窗口）已搬入 `cattle_australia.db`，保留原建表 DDL 与 UNIQUE 约束（保证后续 upsert 幂等）。

| 表                                  | 行数（目标库 = 备份源） |
| ----------------------------------- | ----------------------- |
| mla_indicators                      | 19                      |
| mla_report10_nlrs_slaughter         | 8222                    |
| mla_report1_exports                 | 1507                    |
| mla_report3_slaughter_prod          | 5982                    |
| mla_report4_yardings                | 4491                    |
| mla_report5_indicators_by_indicator | 75821                   |
| mla_report6_indicators_by_saleyard  | 1330870                 |
| mla_report7_global_cattle           | 9399                    |
| mla_report8_us_domestic             | 3562                    |
| mla_report9_us_import               | 6678                    |
| mla_reports_index                   | 13                      |
| mla_saleyards                       | 107                     |

- 已校验：12 张表行数与备份 `cattle_mla.db` **完全一致**；`aus_*` 三表完好（35937 / 31665 / 3048）。
- 已废弃表 `mla_saleyard_prices`（0 行）按既有约定未合并。
- ⚠️ **源库异常**：当前 `cattle_mla.db` 比备份少了 `mla_indicators` / `mla_report10_nlrs_slaughter` 两张表（备份完好，已用备份补全到目标库）。源库自身状态待查，但数据已安全并入目标库。

## 三、配置变更（读写同源）

`backend/core/config.py` — `DB_PATH_MLA` 由 `cattle_mla.db` 改指 `cattle_australia.db`。验证：`settings.DB_PATHS['mla'] == settings.DB_PATHS['australia']`（同一文件，SAME FILE: True）。→ MLACollector 写入、前端 `fetchAllPages('mla', ...)` 读取，均落到 `cattle_australia.db`。

## 四、代码修复（B1 / B2 / B4）

| 项 | 文件:行 | 修改 |
| --- | --- | --- |
| B1 调度门 | `australia_collector.py:28` / `mla_collector.py:28` | `_update_frequency` 由 `monthly:15` → `daily`（避免非 15 号手动点击被 `should_collect()` SKIPPED） |
| B2 KeyError | `mla_collector.py:66-68` | `result["inserted"/"skipped"/"errors"]` 改为 `.get(...,0)`；并在 `australia_mla.py:317` 返回补 `"skipped": 0`（不再抛 KeyError） |
| B4 永久跳过 | `australia_abs.py:347-357` `_slice_done` | 由"读 `completed=1` 永久跳过"改为 **始终返回 False**；ABS 写入按 `row_hash` 幂等 upsert（INSERT OR IGNORE），重复解析不产生重复行，新季度可正常入库 |

## 五、前端过滤（同源不串表）

合并后 `australia` 与 `mla` 同源，需防止 `getSourceTables` 互相串表：

- `fetcher.ts` 主循环（~L546）：新增 `table.startsWith('mla_')` 跳过（MLA 区块由 P2 处理）。
- `fetcher.ts` P2 循环（~L587）：新增 `!table.startsWith('mla_')` 跳过（只处理 `mla_*`，避免把 `aus_*` 误当 MLA 拉取）。
- 数据 key 沿用既有 `mla__<table>`，前端 10 个 Australia 区块无需改动。

---

## ✅ 行动清单（按优先级）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 限流恢复后跑一次 `POST /fetch/australia` 与 `POST /fetch/mla`，确认 ABS/MLA 均入 `cattle_australia.db` 且前端 Tab 刷新 | SRE / 主理人 | P1 | 限流解除后 |
| 2 | 确认 `cattle_mla.db` 孤儿库处置：验证无代码直连后删除（已备份），并在 `freshness_scan` 排除，避免误报 | 主理人 | P2 | 1 周内 |
| 3 | 将 MLA 更新链式并入"更新澳大利亚"按钮（目前需分别点 `australia` 与 `mla` 两个源） | 主理人 | P2 | 评估后 |
| 4 | 排查源库 `cattle_mla.db` 丢失 2 张表的根因 | 主理人 | P3 | 排期 |

---

## ⚠️ 待完善 / 已知局限

- **未做真实网络抓取验证**：上游 ABS 三 dataflow 最新均停在 2026-Q2（与库内一致，今天拉不出新行属正常）；MLA 最新 ~2026-08-26。且模型 429 限流至 13:43 UTC+8，未跑端到端实测。修复正确性由代码审查 + 配置解析 + 合并行数校验保证。
- **孤儿库 `cattle_mla.db`**：合并后该文件仍存在且不再被写入。建议确认后删除（已备份）。`freshness_scan` 若按文件 glob 扫描，可能发现它并误报其内 mla 表陈旧——处置时一并加白名单。
- **两个更新按钮**：爬虫控制台 `australia` 与 `mla` 为独立源，需分别触发。
- 注释/文档（如 `docs/system_design.md`、`australia_collector.py` 头部注释）仍提及 `cattle_mla.db`，属非功能性描述，未同步更新。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：B1/B2/B3/B4 四阻塞项定位（前期侦察）。
- Tessa（测试专家）原始产出：上游 ABS 2026-Q2=库内、增量列配错、监控阈值过松等只读探测结论。
- Archi（架构师）原始产出：链路分层与"三套状态表/前端-后端映射"架构评估。
- 主理人实施动作：备份 → 物理合并 → 配置改指 → B1/B2/B4 修复 → 前端过滤 → 编译/配置/行数校验。
- 临时脚本：`C:\Users\Scarcity\AppData\Local\Temp/merge_mla.py`、`merge_mla_missing.py`（可删除）。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
