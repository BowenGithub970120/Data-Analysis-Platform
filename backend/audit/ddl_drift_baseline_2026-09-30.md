# DDL 漂移审计基线 — 2026-09-30（2026-10-01 更新）

> 本文件是 C3 业务 DDL 收口（Batch-8/9/10）收尾后，对 **unified.db + cattle_global 受审库** 建立的 DDL 漂移审计基线账本。配套原始证据见同目录 `ddl_drift_baseline_2026-09-30.raw.txt`。

## 变更记录

- **2026-09-30**：建立基线。20 受审库、402 表、0 列集漂移、2 白名单、6 列序差异（已知例外）。
- **2026-10-01**：统一 6 处列序差异（faostat_trade / fas_gats_beef_trade / mexico_slaughter×2 / paraguay_slaughter / usda_weekly_meat_production），仅重排列、不动列名/类型。重跑漂移检查：**列序差异降为 0**，EXIT=0。基线更新至干净态。

## 元信息

| 项 | 值 |
| --- | --- |
| 生成时间 | 2026-09-30（2026-10-01 更新至干净态） |
| 工具 | `scripts/ddl_drift_check.py`（check + `--verbose` 模式） |
| 解释器 | managed python 3.13.12 |
| 退出码 | **0（PASS）** |
| 受审库来源 | `AUDITED_DB_GLOBS` = `data/app/logs.db`、`data/app/unified.db`、`data/cattle_global/*.db` |
| 比对轴 | 代码内 `CREATE TABLE` inline DDL 的列集 vs 运行时库真实列集（只读，不建表不写库） |

## 结论

✅ **通过**。代码内的 inline DDL 与 20 个受审库的真实列集**完全一致**，**0 处列集漂移、0 处列序差异**。

这意味着：在当前代码状态下，任何一张被受审库覆盖的表，其「首次建表者」与「其余读取侧兜底 DDL」列集与列序均一致——全新部署（CI / 新机器 / 空库）不会再因「读侧 DDL 少列」或「列序错配」而炸出 `no such column` 或按位取值错位。

## 关键指标

| 指标                                    | 值                              |
| --------------------------------------- | ------------------------------- |
| 代码声明建表（去重表名）                | 100 张                          |
| 受审库                                  | 20 个                           |
| 可比对点（每张表的每份 DDL × 各库形态） | 112 处                          |
| 动态拼接 DDL（无法静态比对，已跳过）    | 3 条                            |
| **列集漂移（失败项）**                  | **0**                           |
| 白名单（有意多形态）                    | 2 处                            |
| 列序差异（不失败）                      | **0（2026-10-01 已统一 6 处）** |
| 受审库内用户表总数                      | 402                             |

## 已知例外（基线容许，未来不得劣化）

### 白名单 2 处 —— `ams_lmr_boxed_beef_cuts`

均为**有意设计**的多形态升级，非疏漏：

- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py:131` — 引导表 V1（无 `section_slug`）
- `backend/src/apps/crawler/cattle_global/infrastructure/adapters/usda_ams_lmr.py:166` — 随后 `_migrate_cuts_dimension` 在线升级到 V2

### 已于 2026-10-01 解决的 6 处列序差异（当前基线：0）

列**集合相同**、仅**顺序**与库内不一致，已统一为运行时库真实顺序（仅重排列、不动列名/类型，对已有库无影响）：

| 表 | 位置 | 调整 |
| --- | --- | --- |
| `faostat_trade` | `faostat_adapter.py:324` | `is_aggregate` / `inserted_at` 对调 |
| `fas_gats_beef_trade` | `fas_gats.py:123` | `reporter_name` 等 4 列移至 `inserted_at` 之后 |
| `mexico_slaughter` | `mexico_senasica.py:46` | `source` / `inserted_at` 对调 |
| `mexico_slaughter` | `mexico_siap_scraper.py:72` | `source` / `inserted_at` 对调 |
| `paraguay_slaughter` | `paraguay_senacsa.py:54` | `source` / `inserted_at` 对调 |
| `usda_weekly_meat_production` | `mars_adapter.py:853` | `raw_report` / `cattle_slaughter_head` 对调 |

## 受审库表数清点（合计 402 表）

| 受审库                                     | 用户表数 |
| ------------------------------------------ | -------- |
| `data/app/logs.db`                         | 11       |
| `data/app/unified.db`                      | 61       |
| `data/cattle_global/_ibge_tmp.db`          | 18       |
| `data/cattle_global/cattle_argentina.db`   | 32       |
| `data/cattle_global/cattle_australia.db`   | 22       |
| `data/cattle_global/cattle_brazil.db`      | 21       |
| `data/cattle_global/cattle_canada.db`      | 19       |
| `data/cattle_global/cattle_climate.db`     | 45       |
| `data/cattle_global/cattle_comtrade.db`    | 6        |
| `data/cattle_global/cattle_europe.db`      | 23       |
| `data/cattle_global/cattle_fao.db`         | 10       |
| `data/cattle_global/cattle_global.db`      | 3        |
| `data/cattle_global/cattle_japan.db`       | 8        |
| `data/cattle_global/cattle_korea.db`       | 5        |
| `data/cattle_global/cattle_mexico.db`      | 5        |
| `data/cattle_global/cattle_new_zealand.db` | 7        |
| `data/cattle_global/cattle_paraguay.db`    | 5        |
| `data/cattle_global/cattle_uk.db`          | 8        |
| `data/cattle_global/cattle_uruguay.db`     | 31       |
| `data/cattle_global/cattle_usa.db`         | 62       |

> 注：`database/backups/**`、`deliverables/gstack/_backups/**` 下的 `.db` 为备份/孤儿副本，**不在**受审范围（脚本 `AUDITED_DB_GLOBS` 仅含上述 20 个活跃库）。

## 边界与重要说明

1. **本工具比对轴**：`代码 inline DDL` vs `运行时库真实列集`。它**不读取 `migrations/` 文件**。
2. **迁移快照的核验是另一轴**：Batch-9（unified 初始迁移快照）、Batch-10（cattle_global 7 张缺失表迁移）中与 inline DDL 的「列集逐列一致」已在各自批次单独核验，ADR-036 确立迁移为 schema 唯一真相源；本基线不再重复该轴。
3. **脚本无 `--baseline` 模式**：`ddl_drift_check.py` 仅打印，不落盘。本报告 + 同目录 `.raw.txt` 即人工固化的基线账本，未来复跑后与本文件比对即可判定漂移。
4. **受审范围刻意收窄**：爬虫各自多库同名表（`prices` / `products` 在 5 个 crawler 库形态不同）尚未治理，**故意不在范围内**——宁可范围小但结论可信，不为覆盖广而塞白名单（见脚本 `AUDITED_DB_GLOBS` 注释）。

## 复现命令

```bash
cd Data-analysis/backend
python scripts/ddl_drift_check.py --verbose
# 退出码 0 = 通过；非 0 = 存在列集漂移，需修复
```

## 未来漂移判定规则

- 若「列集漂移」**> 0** → 失败，必须修复（让读取侧兜底 DDL 与写入侧权威 DDL 逐列一致，宁多勿少）。
- 若「列序差异」**> 0** → 视为新增列序漂移，需评估是否纳入清理或加白名单。
- 若「白名单」条目**失效（stale）** → 清理白名单（避免白名单腐化成僵尸）。
- 若「受审库」数量变化（增删库）→ 同步更新 `AUDITED_DB_GLOBS` 与本文档清点表。
