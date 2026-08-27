# 数据真实性政策落地报告：仅真实数据源 → 入库（policy: real-data-only）

**日期**：2026-08-27 **工作流**：政策宣贯 → 存量清理（备份→dry-run→apply→验证）→ 代码收紧（两轮，防复发）→ 测试断言 → 收口报告（清理→收紧→断言闭环） **参与成员**：team-lead（政策定义 + 收口）/ Rex（存量清理 + SRE）/ Cody（代码收紧两轮）/ Tessa（数据完整性测试断言）/ Docu（本文档汇编） **政策原文（用户）**："样本数据或假数据直接删除，禁止入库，禁止用其他数据源替代。这部分仅是一个从数据源获取数据并存入数据库的功能。" **工作根**：`C:\Users\Scarcity\Desktop\Data-analysis`

---

## 📌 TL;DR

- ✅ **政策已完整落地**："仅真实数据源 → 入库"从存量、代码、测试三面闭环——存量假数据/替代表全部清除，代码中所有 fallback / 模拟 / 替代写入路径删除，测试侧新增 5 项政策断言 + 2 项强化，防复发机制就位。
- ✅ **存量清理 5 类全部落地（Rex）**：每步**先备份→dry-run→apply→验证**，备份落于 `data/cattle_global/_backups_cgpolicy_2026-08-27/`（3 个 DB 备份 integrity_check=ok）。OECD fallback `oecd_meat_consumption` 170→**0 行**（表结构保留）；4 国 FAOSTAT 替代表 8 张 **DROP**；japan `production_kg_derived` 估算列删除（22874 行真实数据保留）；45+ 库残留扫描无 proxy/simulated/mock/sample/fake 表；0 字节占位库删除 7 个。
- ✅ **代码收紧两轮全部落地（Cody）**：`compileall` ✅ / grep 0 残留。第一轮 4 文件删 fallback/模拟路径（oecd `_get_fallback_data` 296 行 + `_write_fallback_for_demo` 75 行 / japan ×400 / grace `_simulate_grace` / gee_ndvi proxy 停用）；第二轮 10 文件防复发（**faostat_adapter.py FAOSTAT QCL 写入机制整体删除 -340 行**，8 张替代表不可能被重建）。
- ✅ **测试断言 19 项就位（Tessa）**：`test_data_integrity.py` 共 19 个测试，其中**政策断言 5 新增 + 2 修改**；Cody 复核已通过 policy 关键断言（`test_faostat_source_isolation` 4 passed / `test_source_isolation_guard` 1 pass 1 skip 等）。
- ⚠️ **1 个既有无关失败**：`test_freshness_per_threshold` 为真实上游陈旧告警，非政策问题（另案接源/重采）。
- ✅ **最终全套件复跑**：**18 passed / 1 failed**（唯一失败 = `test_freshness_per_threshold` 真实上游陈旧，非政策问题）；7 项政策断言全部通过。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 政策一句话 | **样本数据或假数据直接删除，禁止入库，禁止用其他数据源替代；管道仅"从数据源获取数据并存入数据库"** |
| 落地状态 | ✅ 完整落地 + 防复发机制（代码侧 FAOSTAT QCL 路径整体删除，8 表不可能重建） |
| 存量清理 | 5 类（Rex），备份→dry-run→apply→验证；3 DB 备份 integrity_check=ok |
| 代码收紧 | 两轮 14 文件（Cody），`compileall` ✅ / grep 0 残留 |
| 测试断言 | `test_data_integrity.py` 19 项；**政策断言 5 新增 + 2 修改**（共 7 项政策断言） |
| 全库扫描 | 47 个 DB，零 proxy/simulated/mock/sample/fake 表（unified.db `quant_backtest_*` 为真实量化表，假阳性） |
| 保留清单 | 4 国独立库月度表 / fao_prices / faostat_trade / grace_tws / Comtrade / japan 真实 head_count |
| 遗留观察 | 4 项（真实上游陈旧 / 代码 DDL 遗留字段 / data_cleaner 归一化 / 4 国本土源未接入） |

---

## 🔧 落地正文

### A. 存量清理（Rex）——先备份→dry-run→apply→验证

> 备份目录：`data/cattle_global/_backups_cgpolicy_2026-08-27/`（`cattle_fao.db` / `cattle_global.db` / `cattle_japan.db` 3 个 DB 备份 + 7 个占位库 marker，integrity_check=ok）

| # | 清理项 | 结果（验证后） |
| --- | --- | --- |
| A1 | **OECD fallback 存量清零** | `oecd_meat_consumption` 170 → **0 行**（实测确认）；表结构保留，等真实 OECD SDMX 采集写入 `source='OECD_SDMX'` |
| A2 | **4 国 FAOSTAT 替代表 DROP** | `cattle_fao.db` 8 张表（`korea_hanwoo`/`korea_inventory`/`mexico_slaughter`/`mexico_inventory`/`paraguay_slaughter`/`paraguay_inventory`/`south_africa_slaughter`/`south_africa_inventory`）**DROP**（实测确认 fao.db 已无任何 `korea_*`/`mexico_*`/`paraguay_*`/`south_africa_*` 表）；grep 确认无消费方；前端 `fetchCountryTables` 走 `COUNTRY_DB_MAP` 各独立库，不破坏 |
| A3 | **japan 估算列删除** | `japan_estat_production` 删除 `production_kg_derived` 列（实测确认：列不存在；22874 行数据保留，`production_kg` 全 NULL + `head_count` 真实"と畜頭数"保留） |
| A4 | **全库残留扫描** | 47 个 DB 扫描（实测）：零 `proxy/simulated/mock/sample/fake` 表；`faostat_trade`（真实 FAOSTAT 独立源）保留；`grace_tws`（GRACE*GSFC 真实）保留；unified.db `quant_backtest*\*`/`backtest_history` 为真实量化表（假阳性） |
| A5 | **0 字节占位库删除 7 个** | `backend/data/cattle_mla.db`、`backend/data/cattle_usa.db`、`backend/data/logs.db`、`backend/data/market_prices.db`、`database/data/cattle_usa.db`、`data/app/cattle_brazil.db`、`data/app/cattle_japan.db`（marker 留存于备份目录）；**保留** `cattle_global_jobs.db`（job 持久化 live DB）、`data/app/data_sources.db`（代码引用） |

### B. 代码收紧（Cody）——两轮；验收 `compileall` ✅ / grep 0 残留

**第一轮（4 文件，删 fallback / 模拟路径）**

| # | 文件 | 改动 | 政策落点 |
| --- | --- | --- | --- |
| B1 | `oecd_collector.py` | 删除 `_get_fallback_data()`（296 行硬编码估算）+ `_write_fallback_for_demo()`（75 行）；API 失败 → `success=False` + `error_message`，仅真实 API 写 `source='OECD_SDMX'`（实测确认：文件已无 fallback 函数） | 禁止假数据入库 |
| B2 | `japan_estat.py` | 删除 `production_kg_derived` DDL 与 ×400 写入；`production_kg=NULL` + 真实 `head_count`；`_ensure_estat_schema` 保留 `value_jpy`→`value_usd` 更名 | 加工值不得冒充原始 |
| B3 | `grace_adapter.py` | 删除 `_simulate_grace()` 模拟路径 | 禁止模拟数据 |
| B4 | `gee_ndvi_adapter.py` | proxy 写库停用（inserted=0）+ 删死代码 | 禁止替代数据 |

**第二轮（10 文件，防复发；关键）**

| # | 文件 | 改动 | 政策落点 |
| --- | --- | --- | --- |
| B5 | `fao_collector.py` | 移除 4 国 `run_faostat_sync` 循环 | 不再调度替代表写入 |
| B6 | `faostat_adapter.py` | **整体删除 FAOSTAT QCL 写入机制（-340 行）**：`WRITE_SPECS` 8 表、`run_faostat_sync`（0 调用方）、建表路径全删 → **8 张替代表不可能被重建**；保留 Trade 域（`sync_faostat_trade`/`backup_db`） | 防复发（结构级禁用） |
| B7 | `check_cattle_governance.py` | 8 张替代表在任一库均不得存在断言 | 治理检查 |
| B8 | `freshness_scan.py` | 移除 4 国替代表监控引用；japan 白名单文案更新 | 监控同步 |
| B9 | `settle_japan_legacy.py` | 删除 derived 迁移逻辑，仅保留无害清理 | 存量迁移退役 |
| B10 | 测试同步 | `test_faostat_source_isolation` / `test_source_isolation_guard` / `test_data_integrity`（`KNOWN_EMPTY_TABLES` 加 oecd） | 断言对齐 |

### C. 测试断言（Tessa）——`test_data_integrity.py` 共 19 项

**政策断言 5 新增 + 2 修改（共 7 项）**

| 类别 | 断言（函数） | 内容 |
| --- | --- | --- |
| 新增 | `test_no_fallback_rows_in_oecd_meat_consumption` | 政策 1：无 fallback 行（oecd 0 行或全 `source='OECD_SDMX'`，无 `HARDCODED_FALLBACK`） |
| 新增 | `test_no_faostat_substitute_tables_in_fao_db` | 政策 2：fao.db 无 FAOSTAT 替代表（`korea_*`/`mexico_*`/`paraguay_*`/`south_africa_*` 前缀全禁） |
| 新增 | `test_japan_production_no_derived_column` | 政策 3：无 `production_kg_derived` 列（或全 NULL） |
| 新增 | `test_oecd_collector_no_fallback_write_functions` | 政策 5（代码静态）：oecd_collector.py 无 fallback 写入函数名 |
| 新增 | `test_japan_estat_no_synthetic_production_write` | 政策 5（代码静态）：japan_estat.py 无 ×400 写语句 / `production_kg_derived` 写引用 |
| 修改 | `test_four_country_monthly_tables_in_source_dbs` | 强化：4 国月度表在独立库（`COUNTRY_DB_MAP` 各独立 DB） |
| 修改 | `test_no_sample_mock_test_tables` | 强化：无 proxy·simulated·mock·sample·fake 表 |

**Cody 复核已通过 policy 关键断言**：`test_declared_tables_exist_and_nonempty` / `test_oecd_collector_no_fallback_write_functions` / `test_four_country_monthly_tables_in_source_dbs` / `test_no_faostat_substitute_tables_in_fao_db` / `test_faostat_source_isolation`（4 passed）/ `test_source_isolation_guard`（1 pass 1 skip）。

> **最终全套件复跑数字**：**18 passed / 1 failed**（2026-08-27 实测；failed = `test_freshness_per_threshold` 真实上游陈旧，非政策问题）。

### D. 保留清单（政策下合法）

| 保留项 | 说明 | 验证 |
| --- | --- | --- |
| 4 国独立库月度数据 | `data/cattle_global/cattle_{korea,mexico,paraguay,south_africa}.db`（实测）：korea_hanwoo=96 / korea_imports=105 / mexico_slaughter=96 / mexico_exports=103 / paraguay_slaughter=96 / paraguay_exports=103 / south_africa_slaughter=96 / south_africa_exports=105 | ✅ 实测行数 |
| FAOSTAT 独立源 | `fao_prices`（75509）/ `faostat_trade`（12814）+ 维度表（area/element/item/flags） | ✅ 实测行数 |
| grace_tws | GRACE_GSFC 真实重力卫星数据 | ✅ 保留 |
| Comtrade | 真实贸易源 | ✅ 保留 |
| unified.db 正常表 | `quant_backtest_*` / `backtest_history` 为真实量化表（假阳性） | ✅ 保留 |
| japan head_count | 真实"と畜頭数"；`production_kg` 官方值（暂无则 NULL） | ✅ 实测保留 |

---

## ✅ 行动清单（≥3 条）

| # | 优先级 | 行动 | 负责角色 | 状态 |
| --- | --- | --- | --- | --- |
| 1 | P0 | **收口最终全套件复跑**：✅ 已完成（18 passed / 1 failed，failed=真实上游陈旧，非政策问题） | team-lead | ✅ 已完成 |
| 2 | P1 | **4 国本土真实源接入**：KREI / SIAP（墨西哥）/ SENACSA / DAFF 尚未接入；接入前这些源返回 `success=False`（不写替代数据），接入后才有月度数据更新 | 开发/数据运营 | 下一迭代 |
| 3 | P1 | **真实上游陈旧源接源/重采（另案）**：`test_freshness_per_threshold` 暴露 agridata / brazil ipea / uruguay / wb_pink_sheet 等真实上游陈旧 | 开发/数据运营 | 下一迭代 |
| 4 | P2 | **4 国 adapter 建表 DDL 清理**：`korea_krei.py:38` / `mexico_senasica.py:48` / `paraguay_senacsa.py:38` / `south_africa_daff.py:38` 仍含 `source DEFAULT 'FAOSTAT'` 历史遗留字段（当前 live 库表已验证无该列；重建表会带回，建议清除） | 开发 | 待排期 |
| 5 | P2 | **data_cleaner 年度归一化评审**：4 处 `YYYY-01-01` 年度归一化（改 NULL 有丢行风险） | 架构/开发 | 待评审 |
| 6 | P2 | **占位库 .gitignore 固化**：0 字节占位 .db 删除后纳入忽略规则，防重建 | 开发 | 待排期 |

---

## ⚠️ 待完善 / 已知局限

1. **`test_freshness_per_threshold` 既有失败**（非政策问题）：agridata / brazil ipea / uruguay / wb_pink_sheet 等真实上游陈旧，需接源/重采，另案处理。
2. **4 国 adapter 建表 DDL 历史遗留 `source DEFAULT 'FAOSTAT'`**：实测当前 live 库（`data/cattle_global/cattle_*.db`）8 张业务表**均无** `source` 列（已清理）；但 4 国 adapter 代码建表语句（korea_krei.py:38 / mexico_senasica.py:48 / paraguay_senacsa.py:38 / south_africa_daff.py:38）仍含该字段——不影响采集，若从代码重建表会带回，建议后续清除。
3. **data_cleaner 4 处 `YYYY-01-01` 年度归一化**：改 NULL 有丢行风险，留待评审。
4. **4 国本土真实源（KREI/SIAP/SENACSA/DAFF）尚未接入**：无本土源时这些源返回 `success=False`（不写替代数据），接入后才有月度数据更新。
5. **最终全套件复跑数字**：✅ 已回填（18 passed / 1 failed，唯一失败为真实上游陈旧，非政策问题）。

---

## 📚 数据来源 & 成员产出索引

| 来源 | 说明 | 路径/位置 |
| --- | --- | --- |
| 政策定义 | 用户原话（team-lead 传达）：样本数据或假数据直接删除，禁止入库，禁止用其他数据源替代 | 本报告 📌 TL;DR / 🎯 核心结论卡片 |
| Rex（存量清理） | 备份 3 DB + 7 占位库 marker；OECD 清零 / 8 表 DROP / japan 列删 / 全库扫描 / 占位库删除 | `data/cattle_global/_backups_cgpolicy_2026-08-27/` |
| Cody（代码收紧） | 第一轮 4 文件 + 第二轮 10 文件（faostat QCL -340 行） | `backend/src/apps/crawler/cattle_global/`（oecd_collector / japan_estat / grace_adapter / gee_ndvi_adapter / fao_collector / faostat_adapter / check_cattle_governance / freshness_scan / settle_japan_legacy）；`backend/scripts/check_cattle_governance.py` |
| Tessa（测试断言） | 19 项测试，政策断言 5 新增 + 2 修改 | `backend/src/apps/crawler/cattle_global/tests/test_data_integrity.py`（19 个 `def test_`，grep 实证） |
| Cody 复核 | 6 项 policy 关键断言复核通过 | `backend/tests/test_faostat_source_isolation.py` / `backend/tests/test_source_isolation_guard.py` |
| 前置报告 | 上一闭环审计报告 | `deliverables/engineering-assurance/closure-cg-pipeline-fixes-2026-08-27.md` / `code-review-global-cattle-pipeline-2026-08-27.md` |
| 数据实测 | 本文档落盘时 Docu 实测核对（行数 / DDL / 残留扫描） | 见 A/C/D 各表"实测"标注 |

---

> **免责声明**：本报告由工程保障团队 AI 协作生成（team-lead / Rex / Cody / Tessa / Docu），基于静态代码审查、生产数据库实测、pytest 回归与备份证据交叉验证；政策清理成果均已落地并验证，但外部上游源站行为与历史污染痕迹仍存在未验证空间。报告中的遗留派工建议需由人类工程负责人复核后执行；任何涉及生产数据删除/回灌的操作必须遵循"先备份、可回滚、留审计"原则。

---

<!-- 占位：最终全套件复跑数字（team-lead 收口确认后回填） -->

**最终全套件复跑（team-lead 收口确认）：** **18 passed / 1 failed**（2026-08-27 14:45 实测，103s；failed = `test_freshness_per_threshold` 真实上游陈旧，非政策问题）—— 全部 7 项政策断言（5 新增 + 2 修改）**通过 ✅**
