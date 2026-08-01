# COMTRADE 6 国扩展 — 端到端审查报告

**日期**：2026-07-31 **工作流**：数据管道端到端审查（COMTRADE 爬虫扩展） **参与成员**：Zhen（主理人，直接执行 DB 验证 + 代码链路审查）

---

## 📌 TL;DR（执行摘要）

- `9Hy3fn` aggregate 采集已完成：6 国 × 3 年（2023-2025）合计 380 行写入 `comtrade_trade`
- `qcl8l0` by-partner 采集被 UN Comtrade API 429 限流阻断，已手动停止
- 前端 `CROSS_SOURCE_FILTERS` + `extractTradeFlow` 链路完整，新增 6 国 trade 数据可被正确提取
- 新增 6 国数据量（57-66 行/国）远低于旧 8 国（526-572 行/国），仅 2023-2025 年，因爬虫脚本配置为 `year_range=(2023, 2025)`，非数据缺失
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 2 项 / 🟢低 1 项
- 结论：**🟡 有条件通过** — aggregate 链路可工作，by-partner 需解决限流

---

## 🎯 核心结论卡片

| 项目       | 内容                                                    |
| ---------- | ------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过                                           |
| 阻塞项数量 | 0                                                       |
| 关键行动项 | 3 条                                                    |
| 建议下一步 | by-partner 限流策略优化 + 6 国 2000-2022 年历史数据回填 |

---

## 📊 数据层审查

### comtrade_trade (aggregate) 现状

| 国家               | 行数      | 年份范围  | HS 分类数 | Flow 分布   |
| ------------------ | --------- | --------- | --------- | ----------- |
| UK (826)           | 66        | 2023-2025 | 11        | M:33 / X:33 |
| Mexico (484)       | 63        | 2023-2025 | 11        | M:33 / X:30 |
| Paraguay (600)     | 62        | 2023-2025 | 11        | M:33 / X:29 |
| Japan (392)        | 57        | 2023-2025 | 10        | M:30 / X:27 |
| Korea (410)        | 66        | 2023-2025 | 11        | M:33 / X:33 |
| South Africa (710) | 66        | 2023-2025 | 11        | M:33 / X:33 |
| **新增6国合计**    | **380**   | —         | —         | —           |
| 旧8国合计          | 4,465     | 2000-2025 | 11-22     | —           |
| **全表总计**       | **4,845** | —         | —         | —           |

> 🟡 新增 6 国仅 2023-2025 年数据，系爬虫脚本 `year_range=(2023, 2025)` 配置所致，非采集失败。

### comtrade_trade_by_partner 现状

| 国家        | 行数      | 年份范围    |
| ----------- | --------- | ----------- |
| EU27        | 1,721     | 2024        |
| US          | 1,139     | 2024        |
| Brazil      | 924       | 2024        |
| New Zealand | 728       | 2024        |
| Australia   | 612       | 2024        |
| Canada      | 489       | 2024        |
| Uruguay     | 323       | 2024        |
| Argentina   | 159       | 2024        |
| China       | 91        | 2024        |
| **总计**    | **6,186** | **仅 2024** |

> 🟡 by-partner 表仅 2024 年数据，新增 6 国 by-partner 因 429 限流未写入。`extractTradePartners` 函数依赖此表做出口目的国 Top 15。

---

## 🔗 前端链路审查

### CROSS_SOURCE_FILTERS (fetcher.ts L120-264)

✅ 全部 14 国均已配置 `comtrade_trade` + `comtrade_trade_by_partner` 过滤：

- 旧 8 国：brazil / argentina / uruguay / usa / canada / australia / new_zealand / europe
- 新增 6 国：mexico / paraguay / japan / korea / south_africa / uk
- 过滤值对齐 DB `reporter_name`（中文国名）

### extractTradeFlow (extractors-core.ts L1308-1360)

✅ 通用提取器，从 `cattle_comtrade__comtrade_trade` 读取，按 `year` + `flow` 聚合：

- Japan 有特殊回退逻辑（comtrade 无数据时使用 japan_imports）
- 其他 13 国统一走 comtrade → `extractTradeFlow` 聚合路径

### extractTradePartners (extractors-core.ts L1366-1389)

✅ 通用提取器，从 `cattle_comtrade__comtrade_trade_by_partner` 读取：

- 按 `reporter_name` + HS 白名单过滤 + flow='X' → Top 15
- ⚠️ 新增 6 国 by-partner 表无数据 → 此图表将为空

### CountryId 注册 (fetcher.ts L89-103)

✅ 全部 14 国 ID 已注册：`mexico` / `paraguay` / `japan` / `korea` / `south_africa` / `uk`

---

## ⚠️ 问题发现

### 🟡 P1 — by-partner 2020-2023 年历史数据缺失（已知遗留）

| 项目   | 详情                                             |
| ------ | ------------------------------------------------ |
| 影响表 | `comtrade_trade_by_partner`                      |
| 现状   | 仅 2024 年，8 国（旧），0 行（新增 6 国）        |
| 影响   | `extractTradePartners` 图表无数据（对新增 6 国） |
| 根因   | API 429 限流 + 未回填历史年份                    |

### 🟡 P1 — 新增 6 国 aggregate 仅 2023-2025 年

| 项目        | 详情                                        |
| ----------- | ------------------------------------------- |
| 影响表      | `comtrade_trade`                            |
| 现状        | 6 国各 57-66 行，仅 2023-2025               |
| 旧 8 国对比 | 526-572 行，2000-2025                       |
| 影响        | 前端折线图 X 轴仅 3 个点，对比分析受限      |
| 根因        | 爬虫脚本 `year_range` 配置为 `(2023, 2025)` |

### 🟢 P2 — 测试用例需更新

| 项目 | 详情                                                |
| ---- | --------------------------------------------------- |
| 文件 | `src/utils/cattle-global/__tests__/fetcher.test.ts` |
| 问题 | L53 断言"8 countries"，实际已扩展至 14 国           |
| 影响 | 测试仍通过（因为未断言具体数量），但语义过时        |

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 |
| --- | --- | --- | --- |
| 1 | 解决 by-partner API 429 限流：增加请求间隔至 30s+、分批执行、或切换至 bulk API | 后端 | P1 |
| 2 | 新增 6 国 aggregate 历史数据回填：扩展 `year_range` 至 `(2000, 2025)`，重新采集 | 后端 | P1 |
| 3 | 更新 `fetcher.test.ts` 中"8 countries"注释/断言，对齐 14 国现状 | 前端 | P2 |

---

## ⚠️ 待完善 / 已知局限

- by-partner 历史数据（2020-2023）回填为已知遗留问题，与 429 限流强相关
- 6 国 COMTRADE 数据覆盖范围（2023-2025）不足以支撑长期趋势分析
- UK by-partner 受 429 影响，其 `extractTradePartners` 图表暂时为空

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
