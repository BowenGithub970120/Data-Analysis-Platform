# 前端牧区 Tab NDVI 冒名 / 死源清理报告

**日期**：2026-08-28 **工作流**：技术债评估（工作流 5，前端专项） **参与成员**：督导（Zhen，直接执行审计+实施+验证）

---

## 📌 TL;DR（执行摘要）

- **问题确认**：用户指出 `art-supabase-pro` 已改名合并进当前项目 `Data-analysis`，要求核查"牧区 Tab NDVI 标签→土壤湿度/旱情"。经全盘 grep 确认**问题确实存在**，并已修复。
- **三类处置**：
  1. **用户可见 NDVI 冒名**：`NdviSection` 标题"牧区植被指数"→"牧区土壤湿度 / 旱情"；脚本卡片 `pasture_ndvi` displayName"牧区 NDVI 植被指数"→"牧区土壤湿度 / 旱情"。
  2. **后端改名后的契约断裂**：后端 `pasture_ndvi` 表已于 commit `2cbcd1ab` 改名 `pasture_soil_moisture`，前端 4 处仍查旧名（否则牧区真实土壤湿度数据取不到）——已全部同步。
  3. **假 GEE NDVI 死源删除（ADR-003 红线）**：`gee_ndvi` 后端已删，前端仍渲染 `PastureNdviGeeSection`（调已失效 `/gee-ndvi/*` API，注释声称"GEE 卫星反演 NDVI"；审计确认该源**从无真实卫星 NDVI**，是土壤湿度/100 冒名）。已删除该组件 + 其 composable 接线 + API。
- **验证**：`vue-tsc --noEmit` EXIT=0（0 类型错误）；`eslint`（改动文件）0 错误（prettier 自动修复 1 处格式）。
- **阻塞项**：0。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                 |
| ---------- | ---------------------------------------------------- |
| 整体评级   | 🟢 通过（冒名/死源已清理，真实土壤湿度数据契约修复） |
| 阻塞项数量 | 0                                                    |
| 关键行动项 | 3 条（见下）                                         |
| 建议下一步 | 提交；牧区指标命名统一为"土壤湿度/旱情"，禁复用 NDVI |

---

## 🔍 发现与处置（按类别）

### A. 用户可见 NDVI 冒名（牧区 Tab）

| # | 严重度 | 文件 | 问题 | 修复 |
| --- | --- | --- | --- | --- |
| A1 | 🟠高 | `sections/global/NdviSection.vue` | 标题"牧区植被指数"（实际显示土壤湿度 GWETPROF/蒸散/温度） | 标题→"牧区土壤湿度 / 旱情"；空态文案、注释、数据源注释（`/climate/ndvi`→`/climate/soil-moisture`）同步更正 |
| A2 | 🟠高 | `api/system/cattle-global-scripts.ts` | `pasture_ndvi` 卡片 displayName"🛰️ 牧区 NDVI 植被指数" | →"🌱 牧区土壤湿度 / 旱情" |
| A3 | 🟡中 | `sections/pasture/PastureNdviSection.vue` | 注释"牧区植被/气象指数" | →"牧区土壤湿度/气象指数"（组件内部标签土壤湿度/蒸散/温度本就正确） |

### B. 后端改名后的契约断裂（pasture_ndvi → pasture_soil_moisture）

| # | 严重度 | 文件 | 问题 | 修复 |
| --- | --- | --- | --- | --- |
| B1 | 🔴严重 | `utils/cattle-global/climate/climate-base.ts` | `tbl(result, 'pasture_ndvi')` 查已删除旧表名，牧区土壤湿度数据取不到 | →`'pasture_soil_moisture'`（后端 DB 表已 RENAME） |
| B2 | 🔴严重 | `views/system/crawler-console/CattleGlobalPanel.vue` | `CLIMATE_SOURCES` / `climateSubSources` 用旧源名 `pasture_ndvi` 触发采集 | →`pasture_soil_moisture` |
| B3 | 🟠高 | `api/system/cattle-global-scripts.ts` | `CattleGlobalScriptKey` union + const 对象 + 卡片 key 仍 `pasture_ndvi` | 全改 `pasture_soil_moisture`（卡片数 51→50） |

### C. 假 GEE NDVI 死源删除（ADR-003：假数据删除）

| # | 严重度 | 文件 | 问题 | 修复 |
| --- | --- | --- | --- | --- |
| C1 | 🔴严重 | `sections/pasture/PastureNdviGeeSection.vue` | 渲染"GEE 卫星 NDVI 植被指数"，调已删后端 `/gee-ndvi/*`，声称有真实卫星 NDVI（实际无） | `git rm` 删除组件 + 移除 `PastureDashboard.vue` 接线与 import |
| C2 | 🔴严重 | `composables/use-pasture-health.ts` | 混合假 GEE NDVI 与真实 GRACE；NDVI 部分调死 API | 剥离 NDVI/fake GEE 部分（保留 GRACE：loading/error/selectedRegion/twsChartOption/twsSummary/twsTrend/fetchAll/selectRegion） |
| C3 | 🔴严重 | `api/market/cattle-global.ts` | `getNdviRegions/Series/Summary` + `GEE_NDVI_*` API 指向已删后端 | 删除（无其余引用） |
| C4 | 🟠高 | `api/system/cattle-global-scripts.ts` | `gee_ndvi` 卡片 + union + const 残留 | 删除 |

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 提交本次前端修复（契约同步 + 死源删除 + 冒名更正） | 督导 | P0 | 本次 |
| 2 | 记忆收口：本仓前端牧区 NDVI 误标已清零，删除原"另仓待办"诊断 | 督导 | P1 | 本次 |
| 3 | 牧区真实数据展示层已统一为"土壤湿度/旱情"；后续新增牧区指标**禁止复用 NDVI 命名** | 全员 | P2 | 规范 |

---

## ⚠️ 待完善 / 已知局限

- 仅验证类型检查（vue-tsc 0 错误）+ ESLint（0 错误）；未跑全量前端 vitest/e2e。既有 `soi-dual-axis.test.ts` 的 `pastureNdvi: []` fixture 仍有效（属性名未改）。
- **内部 TS 属性名 `pastureNdvi`**（类型 `PastureNdviPoint`，映射真实土壤湿度字段）本次**保留未改名**——属开发内部键，不影响用户可见文案。若后续做代码诚实化可再重命名（波及 `climate.ts:291` / `climate-base.ts` EMPTY_CLIMATE / `PastureDashboard.vue:50` / 测试 共 5 处），本次为控制回归风险未动。
- 删除前已全量 grep 确认 `PastureNdviGeeSection` / `getNdvi*` / `gee_ndvi` / `pasture_ndvi` 无外部残留引用，删除安全。

---

## 📚 数据来源 & 成员产出索引

- 督导（本人）直接执行：全仓引用核查（grep）→ 确认 `gee_ndvi` 为假死源、`pasture_ndvi` 属后端改名契约断裂 → 实施 12 处文件改动 + 删除 1 个组件 → 验证（vue-tsc + eslint）。
- 子代理 `architect` / `code-reviewer` 本环境不可用（沿用既有会话结论），由督导代行审计与实施，遵循铁律：删除组件前全量查引用确认无外部消费。
- 后端事实依据：commit `2cbcd1ab`（`gee_ndvi` 全链路删除、`pasture_ndvi`→`pasture_soil_moisture` 改名）；ADR-003「库只存原始真实源数据，禁加工/冒名」。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
