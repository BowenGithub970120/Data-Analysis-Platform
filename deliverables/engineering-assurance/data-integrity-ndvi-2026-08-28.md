# 数据真实性审计 — NDVI / 牧区气候源（ADR-003 合规核查）

**日期**：2026-08-28 **工作流**：数据真实性审计（ADR-003：数据库只保留从数据源获得的原始数据） **参与成员**：工程督导 Zhen（主理人，直接执行审计与决策汇编）

> 说明：本环境无可用的 `code-reviewer` / `architect` 子代理（启动即报 "not available"），无法走正式双人复核。审计由督导直接完成并汇编，关键专业判断已交叉核对代码与数据库实测，结论如实呈现，重大删除/改名决策仍须用户确认。

---

## 📌 TL;DR（执行摘要）

- 全局结论：系统**不存在真实卫星 NDVI**（MODIS/GEE）数据。所谓"NDVI"有两路，均为**冒名**：
  1. `gee_ndvi` —— 土壤湿度 `sm/100` 冒充 NDVI，表已删、采集器报失败，仅剩死代码。
  2. `pasture_ndvi` —— 真实 NASA POWER `GWETPROF` 土壤湿度，但被命名为/标注为 "NDVI"。
- 真实可用源：`grace`（GRACE*GSFC TWS，2032 行）、`pasture_pdsi`（NCDC PDSI，仅美国）、`pasture_weather*\*`（NOAA/OpenWeather 真实天气）。
- 严重度分布：🔴严重 2 项 / 🟠高 1 项 / 🟡中 2 项 / 🟢低（真实源保留）3 项
- 阻塞：需用户确认 `pasture_ndvi`（改名保留真实数据 vs 删除）与 `pasture_spei`（派生指数保留 vs 删除）两项决策后方可执行改名/删除。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                       |
| ---------- | ---------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（冒名项待清理，真实源合规）                  |
| 阻塞项数量 | 2（pasture_ndvi 处置、pasture_spei 处置）                  |
| 关键行动项 | 4 条（见行动清单）                                         |
| 建议下一步 | 用户确认两项决策 → 备份 → 执行删除/改名 → 跑治理脚本与测试 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🔴严重 | 冒名/死代码 | `infrastructure/adapters/gee_ndvi_adapter.py`、`collectors/gee_ndvi_collector.py`、`application/handlers/gee_ndvi_handler.py`、`api/gee_ndvi.py`；`core/router_registry.py:289`；`core/config.py:441`；`source_catalog.py:138`；`repositories/_base_repositories.py:524`；`collectors/__init__.py:127` | `gee_ndvi` 为土壤湿度冒充 NDVI 的**已停用死源**：proxy 表已删、collector 报 `success=False`、router 未挂载，但代码与注册仍残留，且 handler 仍查询已不存在的 `gee_ndvi_proxy` 表。 | 彻底删除死代码与全部注册（无数据损失） | 督导 |
| 2 | 🔴严重 | 冒名（数据真实但命名虚假） | `infrastructure/adapters/pasture_ndvi_adapter.py:41,81`；`api/climate_extra.py:10,117`；`source_catalog.py:116`；`repositories/_base_repositories.py:346`；`config.py:426` | `pasture_ndvi` 表列实为 `soil_moisture/evapotranspiration/temp`（NASA POWER 真实土壤湿度，4320 行），但 SOURCE 名、`source_catalog.real_upstream="MODIS/NASA NDVI API"`、`climate_extra` 标注"NDVI 牧区植被指数" 均冒名为 NDVI。 | 改名 `pasture_soil_moisture` 并更正全部标注（保留真实数据 = "替换真实"） | 督导 |
| 3 | 🟠高 | 派生/加工（非原始源） | `infrastructure/adapters/pasture_spei_adapter.py:279-308`；`source_catalog.py:115` | `pasture_spei`（4480 行）由 `pasture_weather_monthly` 真实天气经 Thornthwaite + **正态近似**（docstring 自承"简化，非 log-logistic"）计算 SPEI，属加工/派生，非原始源数据；`source_catalog` 标注"SPEI 干旱指数 API"不实（实为计算）。严格 ADR-003（只留原始数据、不做加工）属违规。 | 用户决策：保留（真实科学指数派生）或 删除（严读 ADR-003） | 督导 |
| 4 | 🟡中 | 元数据不实 | `source_catalog.py:116,138,115` | `pasture_ndvi` 写 MODIS NDVI（假）；`gee_ndvi` 标 `status=ACTIVE`（已停用）；`pasture_spei` 写 "SPEI API"（实为计算）。 | 随 #1/#2/#3 清理一并更正 | 督导 |
| 5 | 🟡中 | 孤儿配置 | `core/router_registry.py:289` | `_SKIP_ROUTERS` 残留 `gee_ndvi_router` 跳过项；因 `router.py:209` 已注释挂载，当前不报错但属死配置。 | 随 #1 删除该项 | 督导 |
| 6 | 🟢低 | 真实源（保留） | `infrastructure/adapters/grace_adapter.py`；`pasture_pdsi_adapter.py`；`pasture_weather_*.py` | `grace_tws`（2032 行，GRACE*GSFC 实测，`_simulate_grace` 已删，仅 `INSERT` 真实 CSV）；`us_pdsi_state`（NCDC CAG 真实 PDSI，仅美国）；`pasture_weather*\*` 真实天气。均合规，保留。 | 无需改动 | 督导 |
| 7 | 🟡中 | 待核查 | `pasture_drought_index` 表（库中存在，本次未追源） | 可能为 SPEI/PDSI 复合，来源未核实，建议后续单独核查真实性。 | 列入已知局限，另行核查 | 督导 |

---

## 🏗️ 数据模型影响评估（ADR-003）

- `pasture_ndvi → pasture_soil_moisture` 改名：涉及 DB 表重命名（`CREATE TABLE new AS SELECT * FROM old; DROP old;` + `fetch_state`/`_fetch_state` 中 `source='pasture_ndvi'` 行更新），以及 adapter/collector/CLI/climate_extra DDL/SOURCE 常量、source_catalog、repositories、config、测试、脚本共约 10+ 处引用。**数据零损失**（底层 soil_moisture 真实）。
- `gee_ndvi` 删除：表已不存在，纯代码清理，零数据风险。
- `pasture_spei` 删除（若选）：删表 + adapter/collector/repositories/source_catalog 引用；若保留，仅需更正 source_catalog 标注（"由真实天气计算"而非 "API"）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 删除 `gee_ndvi` 死代码与全部注册（adapter/collector/handler/api/router_registry/config/source_catalog/repositories/tests/scripts），执行前完整备份 | 督导 | P0 | 用户确认后 |
| 2 | `pasture_ndvi` 改名 `pasture_soil_moisture` + 更正全部冒名标注（SOURCE、source_catalog.real_upstream、climate_extra 文案、频率映射、repositories/config、测试、脚本），DB 表重命名迁移 + 备份 | 督导 | P0 | 用户确认后 |
| 3 | `pasture_spei` 处置：保留（更正标注）或 删除（严读 ADR-003） | 用户/督导 | P1 | 用户决策 |
| 4 | `source_catalog` / `router_registry` 元数据与孤儿项清理 | 督导 | P1 | 随 #1/#2 |
| 5 | 跨仓库核查：前端 `art-supabase-pro` 牧区图表 NDVI 标签（本仓无前端，需另仓处理） | 用户 | P2 | 后续 |

---

## ⚠️ 待完善 / 已知局限

- `pasture_drought_index` 表来源未核实，建议后续单独审计（可能属派生复合指数）。
- 前端（art-supabase-pro）牧区 Tab 的 NDVI 标签不在本仓，无法在此一并修正；若之前曾以 "NDVI" 呈现土壤湿度，须在该仓更正为"土壤湿度/旱情"。
- `pasture_pdsi` 仅覆盖美国本土 15 州（docstring 已诚实说明），非全球牧区，使用时应标注范围。

---

## 📚 数据来源 & 成员产出索引

- 数据库实测：`data/cattle_global/cattle_climate.db`（pasture_ndvi 4320 行 soil_moisture；pasture_spei 4480；grace_tws 2032；无 gee_ndvi/gee_ndvi_proxy 表）
- 代码核对：`backend/src/apps/crawler/cattle_global/` 下 adapters/collectors/handlers/api/core/source_catalog/repositories
- `code-reviewer` / `architect` 子代理：本环境不可用（启动失败），未产出独立报告，审计由督导直接完成并汇编。

---

> 本报告由工程保障团队 AI 协作生成，关键决策（删除/改名/派生指数保留）请由人类工程负责人复核。
