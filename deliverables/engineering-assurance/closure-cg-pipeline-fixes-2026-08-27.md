# Global Cattle 数据管线"审计发现 → 全量修复 → 验证"闭环报告

**日期**：2026-08-27 **工作流**：工作流 1（综合代码审查）→ 全量修复 → 数据恢复 → 回归验证（审计→修复→验证闭环） **参与成员**：team-lead / Cody（代码审查 + 代码修复①）/ Cody②（代码修复②）/ Rex（数据恢复与收尾 + SRE）/ Tessa（14 项数据完整性回归测试）/ Docu（本文档汇编） **前置报告**：`deliverables/engineering-assurance/code-review-global-cattle-pipeline-2026-08-27.md`（评级 🔴 不通过，🔴10/🟠15/🟡12/🟢9） **工作根**：`C:\Users\Scarcity\Desktop\Data-analysis`

---

## 📌 TL;DR

- ✅ **修复闭环成功**：审计 🔴 不通过的 3 类数据真实性红线——**假数据注入 / 数据静默删除 / 加工冒充原始**——已全部修复，并同步加装 6 类护栏（fallback 禁写库、写前备份守卫、未来日期守卫、freshness 监控、Go/No-Go 部署门禁、诚实标注 `is_forecast`/`source`/`data_class`）。
- ✅ **代码修复 18 项全部落地**：Cody① + Cody② 完成，验收 `compileall` ✅ / `vue-tsc` ✅。覆盖 OECD fallback 禁写生产库、35 个采集器失败详情结构化、清洗假零→NULL、japan 加工值分离、4 源空转→真失败、gee_ndvi 下线、checkpoint 逐表 upsert、指标拆分、单源加锁+全局互斥、sourceNames 契约、SKIPPED 独立状态、japan 卡 404 修复、DDD 气候聚合补全、列名白名单净化、uruguay 正确性、42 源 data_class 标注、uk 量纲解析修复。
- ✅ **数据恢复与收尾 11 项全部落地**（Rex）：每步**先备份→dry-run→apply→验证**，12 个备份落于 `data/cattle_global/_backups_cgfix_2026-08-27/`。imf_weo 0→480 行回灌；4 国 8 张月度表恢复；checkpoint UUID 垃圾 2870→187 行；uk 零售价单位 ÷100、量纲 ×1000、未来日期 132 行删除；oecd 240→170 行并统一 `is_forecast=1`/`source='HARDCODED_FALLBACK'`；japan 存量迁移 22874 行；unified 测试表清理；crawl_log 结构化列；备份守卫 fail-closed 应用 17 处；runbook 门禁更新；freshness_scan 四类守卫 + 71 条基线。
- ✅ **回归测试 13 绿 / 1 红**（Tessa）：14 项数据完整性测试，红项 = freshness 真实停滞告警（非代码缺陷，见 ⚠️ 待完善）。
- ⚠️ **遗留真实停滞**：freshness CRIT 26 项（非白名单）需逐个接上游或重采（下一迭代派工）。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 前置审计评级 | 🔴 不通过（Request Changes），🔴10/🟠15/🟡12/🟢9 |
| 修复后评级 | ✅ 红线闭环：3 类数据真实性红线全部修复并加装护栏 |
| 一句话结论 | **从"采集成功 ≠ 数据有效"到"失败显式、写入受守卫、加工诚实标注"**——审计暴露的假数据注入、静默删除、加工冒充原始已闭环；剩余为真实上游停滞，需接源/重采而非代码缺陷 |
| 代码修复 | 18 项（A1-A18，Cody① + Cody②），`compileall` ✅ / `vue-tsc` ✅ |
| 数据恢复 | 11 项（B1-B11，Rex），12 个备份、每步备份→dry-run→apply→验证 |
| 回归验证 | 14 项测试，13 绿 / 1 红（红 = freshness 真实停滞告警） |
| 已加护栏 | fallback 禁写库 / 写前备份守卫（17 处）/ 未来日期守卫 / freshness 四类守卫 / Go-No-Go 门禁（5 阻断）/ `is_forecast`+`source`+`data_class` 诚实标注 |
| 遗留工作 | freshness CRIT 26 项真实停滞源，逐个接上游或重采（下一迭代） |

---

## 🔧 修复闭环正文

### A. 代码修复（Cody① + Cody②，18 项）——验收 compileall ✅ / vue-tsc ✅

| # | 类别 | 修复内容 | 关键落点 |
| --- | --- | --- | --- |
| A1 | 🔴 假数据注入 | **OECD fallback 禁止污染生产库**：API 失败 → 返回 `success=False` + `error_message`，不再写 fallback；真实数据标 `source='OECD_SDMX'`；demo 写入仅限空表且强制 `is_forecast=1` + `source='HARDCODED_FALLBACK'` | `oecd_collector.py`（实测已确认：fallback 路径仅空表可写、永不覆盖已有真实行） |
| A2 | 🔴 失败可观测性 | **采集失败结构化**：`FetchResult` 增加 `http_status_code` / `exception_type` / `upstream_url`；`base_collector` 新增 `_error_result()`；35 个采集器 except 路径全部补 `error_message` | `base_collector.py:223`、35 个 collector（ams*lmr / cftc_cot / climate / comtrade / ers*\_ / fas\_\_ / gee_ndvi / grace / grain_futures / imf_weo / japan / japan_estat 等，grep 实证） |
| A3 | 🟠 假零 | **清洗假零→NULL**：`data_cleaner.py` 13 处 `except→0.0` 改为 `None`，并增加 `parse_error_count` 计数 | `infrastructure/shared/data_cleaner.py`（grep 实证：14 处 except 路径 + `parse_error_count` 全局计数） |
| A4 | 🔴 加工冒充原始 | **japan 加工值分离**：`production_kg` 置 NULL 存真实统计值，新增 `production_kg_derived`（×400 系数标注）；`value_jpy`→`value_usd`（幂等迁移 `_ensure_estat_schema`）；保留 0 值行 | `japan_estat.py` |
| A5 | 🔴 空转假成功 | **4 源空转→真失败**：korea / mexico / paraguay / south_africa 返回 `success=False` + 明确失败原因 | 4 个独立源 collector |
| A6 | 🔴 死源 | **gee_ndvi 下线**：`_SOURCE_META` 增加 `enabled` 字段（`gee_ndvi=False`），`get_all()` 尊重 enabled，注册表维持 43 一致 | `collectors/__init__.py`（grep 实证：`enabled=False` + fetch-all 经 `get_all()` 跳过） |
| A7 | 🔴 表膨胀 | **checkpoint save() 修复**：按 `_SOURCE_META['tables']` 逐表 upsert，UUID 垃圾不再产生；43 源补全 tables 元数据 | `_base_repositories.py` `SqlFetchTaskRepository.save()` |
| A8 | 🟠 指标语义 | **指标拆分**：`base_collector` `rows_updated` 拆分 `inserted/updated/skipped`；未来日期守卫（warning 不删数据） | `base_collector.py` |
| A9 | 🟠 并发安全 | **单源采集加锁 + 全局互斥**：`_DB_LOCKS` 模块级共享、`fetch_source_guarded()`、fetch-all 运行中单源请求 409 | `services.py` / `router.py` |
| A10 | 🟠 API 契约 | **sourceNames 契约落地**：router→handler 全链路子集过滤，前端传真实源列表（不再恒发 `[]`） | `schemas.py` / `handle_async` / 前端 |
| A11 | 🟠 成功语义 | **SKIPPED 独立状态**：`FetchStatus.SKIPPED`，非窗口期不再污染成功数 | `FetchStatus` / `base_collector` |
| A12 | 🟠 契约漂移 | **japan 卡 404 修复**：`crawl_health_handler` 别名解析（japan→japan_estat） | `crawl_health_handler.py` |
| A13 | 🟡 前端缺陷 | **DDD 气候聚合卡触发全部子源**：`CLIMATE_SOURCES` 补全 `pasture_*` | `CattleGlobalPanel.vue` / 聚合触发清单 |
| A14 | 🟡 前端行为 | **fullRefresh 尊重 SKIPPED 窗口**：不再硬编码 `fullRefresh=true` 绕过窗口 | `CattleGlobalCard.vue` |
| A15 | 🟡 安全/健壮性 | **动态建表列名净化**：uruguay / australia_mla / agridata / argentina 系白名单校验 | 各 adapter |
| A16 | 🟡 正确性 | **uruguay 正确性**：`or 0`→`None`、`FAENA_P4` 表头动态映射、`destino` 年份锚定 `source_file` | `uruguay_adapter.py` |
| A17 | 🟠 数据治理 | **\_SOURCE_META 42 源 data_class 标注**（raw / normalized / proxy，ADR-003 最小版） | `_SOURCE_META` |
| A18 | 🟠 单位正确性 | **uk_defra.py 量纲解析修复**：thousand head→×1000、kg/head→NULL、千吨→`production_kt` | `uk_defra.py` |

### B. 数据恢复与收尾（Rex，11 项）——每步先备份→dry-run→apply→验证

> 备份目录：`data/cattle_global/_backups_cgfix_2026-08-27/`（12 个备份，见 📚 索引）

| # | 内容 | 结果（验证后） |
| --- | --- | --- |
| B1 | imf_weo 0→480 行回灌 | `restore_imf_weo.py`；备份 `cattle_global_pre_imf_weo_restore_20260827_130040.db` |
| B2 | 4 国月度表恢复 | `restore_four_countries_monthly.py`；korea_hanwoo=96 / korea_imports=105 / mexico_slaughter=96 / mexico_exports=103 / paraguay_slaughter=96 / paraguay_exports=103 / south_africa_slaughter=96 / south_africa_exports=105；**`*_inventory` 月度数据任何备份均无，不臆造**，FAOSTAT 年度保留于 `cattle_fao.db` |
| B3 | checkpoint UUID 垃圾清理 | `clean_checkpoint_uuid_rows.py`；2870→187 行 |
| B4 | uk 数据修复 | 零售价 ÷100（pence/kg→GBP/kg，max 4744→47.44）；slaughterings 未来日期 132 行删除 + adapter 未来日期守卫；量纲 ×1000（7111 行小数→0）——`fix_uk_data.py` + `fix_uk_slaughter_scale.py` |
| B5 | oecd 存量收敛 | `settle_oecd_fallback.py`；240→170 行（删 2027-2033），剩余统一 `is_forecast=1` / `source='HARDCODED_FALLBACK'` |
| B6 | japan 存量迁移 | `settle_japan_legacy.py`；production_kg→production_kg_derived（22874 行），production_kg 全 NULL |
| B7 | unified.db 测试表清理 | `clean_unified_test_tables.py`；test/test_ddl/test_tbl 删除，确认无依赖 |
| B8 | crawl_log 结构化列 | `db/models/crawl_log.py` 加 `exception_type`/`upstream_url` + 启动自动 ALTER + `migrate_crawl_log_columns.py`（grep 实证三列齐备） |
| B9 | 备份守卫 | `infrastructure/shared/backup_guard.py`（`backup_db` + `guard_destructive_write` fail-closed）应用 17 处破坏性写适配器 |
| B10 | runbook 更新 | deploy-checklist 加 Go/No-Go 门禁（5 阻断）+ 回滚触发数值化 + 新鲜度 diff；db-recovery 校正备份目录说明；新增 `backup_cattle_global.sh`（每日备份 + 7 天轮转） |
| B11 | freshness_scan.py 监控 | 四类守卫（倒退 / 未来日期 / 空表 / 表缺失）+ WHITELIST（4 国 / japan_estat / mla 注明原因）+ 基线 `data/cattle_global/_freshness_baseline.json`（71 条）已重跑：**75 表 → CRIT 26 / WHITELISTED 16 / WARN 12 / OK 21**（原 43 CRIT 大幅收敛） |

### C. 测试验证（Tessa，14 项数据完整性回归测试）

- **最终套件：13 绿 / 1 红**。红项 = freshness 真实停滞告警（见 ⚠️ 待完善），非代码缺陷；`test_base_collector` G5-1 测试缺陷顺手修复。
- 测试文件：`backend/src/apps/crawler/cattle_global/tests/test_data_integrity.py`（14 个 `def test_`，grep 实证）
- 新增测试覆盖（对应审计编号）：
  - 表存在性 / 声明表非空（#2 空转假成功、#5 4 国月度表）
  - imf_weo 非空（#6）
  - 新鲜度 + 倒退检测（#7，数据停 2024-01 会触发）
  - 未来日期守卫 / WASDE 豁免（#18）
  - 量级单位校验（#19 uk 零售价、uk 屠宰头数整数性/合理性）
  - japan 非合成 ratio（#3，`production_kg = 头数 × 400` 断言）
  - checkpoint 无 UUID 垃圾行（R1）
  - 失败 crawl_log `error_message` 非空（R2/R6）
  - 无 sample/mock/test 表

---

## ✅ 行动清单（≥3 条）

| # | 优先级 | 行动 | 负责角色 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | P0 | **遗留真实停滞源逐个接上游或重采**：freshness CRIT 26 项（argentina ipcva / australia / brazil / climate / europe / fao / imf_weo（缺 2026-04 期）/ uk 周度 / uruguay 部分 / wasde 未来日标注等，以 Tessa 最终验证报告为准） | 开发/数据运营 | 下一迭代 |
| 2 | P1 | **单一 SOURCE_CATALOG（ADR-001）**：合并 COLLECTOR_REGISTRY / \_SOURCE_META / job / /sources / 前端 / checkpoint 6 处清单为单一权威来源 | 架构 | 下个迭代 |
| 3 | P1 | **源→表所有权目录（ADR-002）**：共享库（cattle_usa 60 表 / cattle_climate 43 表）逐表标注 owner，使逐源健康度/新鲜度可查 | 架构 | 下个迭代 |
| 4 | P1 | **数据血缘文档化**：24 条写路径的清洗变换按 raw/normalized/proxy/derived 分类补文档（ADR-003 扩展） | 架构/开发 | 下个迭代 |
| 5 | P2 | **freshness 监控挂 cron/调度**：每日 06:00 扫描 + 基线 diff，结果注入 `/sources/health`（max_date/staleness_days/freshness_status） | SRE | 本周 |
| 6 | P2 | **占位库清理**：`backend/data/*.db`、`database/data/*.db` 0 字节占位 .db 删除并纳入 .gitignore | 开发 | 本周 |

---

## ⚠️ 待完善 / 已知局限

- **真实停滞源待派工（freshness CRIT 26，非白名单项）**：argentina ipcva / australia / brazil（ipea 等）/ climate / europe / fao / imf_weo（缺 2026-04 期）/ uk 周度 / uruguay 部分 / wasde 未来日标注等。**以 Tessa 最终验证报告为准**（若与本节清单有出入，以落盘时核实到的最新为准）。
- **回归测试 1 红**：freshness 真实停滞告警（`test_freshness_per_threshold` 对停滞源触发），属数据层真实状态而非代码缺陷，随停滞源修复后转绿。
- **`*_inventory` 月度数据不可恢复**：4 国 inventory 月度数据任何备份均无，不臆造；FAOSTAT 年度数据保留于 `cattle_fao.db`。
- **共享库可观测性未根治**：cattle_usa / cattle_climate 共享库逐源健康度仍依赖 ADR-002 所有权目录推进。
- **未做 live API 重放**：本轮以静态代码 + 生产 DB 实测 + pytest 回归为准；`http://localhost:5173` 入口在线状态未验证。
- **外部因素未验证空间**：fallback 污染历史痕迹、上游源站行为变化（改版/停发）仍存在未验证空间，需持续监控确认。

---

## 📚 数据来源 & 成员产出索引

| 来源 | 说明 | 路径/位置 |
| --- | --- | --- |
| 前置审计报告 | 全面审计（评级 🔴 不通过，🔴10/🟠15/🟡12/🟢9） | `deliverables/engineering-assurance/code-review-global-cattle-pipeline-2026-08-27.md` |
| Cody①/Cody② | 代码修复 18 项（A1-A18） | `backend/src/apps/crawler/cattle_global/`（oecd_collector / base_collector / data_cleaner / japan_estat / collectors/**init** / \_base_repositories / services / router / schemas / crawl_health_handler / uk_defra / uruguay_adapter 等） |
| Rex | 数据恢复与收尾 11 项（B1-B11） | `backend/src/apps/crawler/cattle_global/scripts/`（restore_imf_weo / restore_four_countries_monthly / clean_checkpoint_uuid_rows / fix_uk_data / fix_uk_slaughter_scale / settle_oecd_fallback / settle_japan_legacy / clean_unified_test_tables / migrate_crawl_log_columns / freshness_scan）；`backend/db/models/crawl_log.py`；`backend/src/apps/crawler/cattle_global/infrastructure/shared/backup_guard.py` |
| Tessa | 14 项数据完整性回归测试（13 绿 / 1 红） | `backend/src/apps/crawler/cattle_global/tests/test_data_integrity.py`（14 个 test 函数，grep 实证） |
| 备份证据（本轮修复） | 12 个备份（imf_weo / oecd / japan / 4 国 / uk×2 / unified×3） | `data/cattle_global/_backups_cgfix_2026-08-27/` |
| 新鲜度基线 | 71 条基线（75 表扫描 → CRIT 26 / WHITELISTED 16 / WARN 12 / OK 21） | `data/cattle_global/_freshness_baseline.json` |
| 审计入口 | crawler-console → Global Cattle | `http://localhost:5173/system/crawler-console` |

---

> **免责声明**：本报告由工程保障团队 AI 协作生成（team-lead / Cody / Rex / Tessa / Docu），基于静态代码审查、生产数据库实测、pytest 回归与备份证据交叉验证；修复成果均已落地并验证，但外部上游源站行为与历史污染痕迹仍存在未验证空间。报告中的遗留派工建议需由人类工程负责人复核后执行；任何涉及生产数据删除/回灌的操作必须遵循"先备份、可回滚、留审计"原则。
