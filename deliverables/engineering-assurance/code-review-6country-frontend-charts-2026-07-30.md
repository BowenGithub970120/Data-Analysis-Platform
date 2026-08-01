# 6 国（MX/PY/IN/JP/KR/ZA）前端图表一致性验证报告

**日期**：2026-07-30 **工作流**：1（综合代码审查 / 一致性验证） **参与成员**：Cody（代码审查师）、Archi（系统架构师）

---

## 📌 TL;DR（执行摘要）

- 整体结论：**后端 DB schema 与前 ext5 个新 extractor 字段 100% 一致（0 处错位）**；前端 Section 渲染接线发现 **2 处缺陷**（1 高 1 中），其余 23 项接线正确。
- 严重度分布：🔴严重 0 项 / 🟠高 1 项 / 🟡中 1 项 / 🟢低 0 项（另 23 项通过）
- 对"6 国后端数据是否都在前端作图"的回答：**基本是，但有两个缺口** —— ① KR 韩牛等级价格在"全量视图"漏图；② `domesticTrade` 提取了却从未可视化。
- 阻塞 / 非阻塞：**非阻塞**（不影响 TypeScript 编译、不影响已正确接线的图表），但属于功能/质量缺陷，建议本迭代修复。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过 |
| 阻塞项数量 | 0 |
| 关键行动项 | 2 条（修复 gradePrices 全量视图漏图；决策 domesticTrade 接线或移除） |
| 建议下一步 | 先补 Downstream 非 embedded 分支 gradePrices 卡片；再就 domesticTrade 决定是否接线渲染或删除以避免死代码 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 功能缺失 / 双分支不一致 | `CountryDownstreamSection.vue:206`（ChainSection 非 embedded 分支） | KR 韩牛等级价格（`extended.gradePrices`）仅在 `embedded` 分支（第 56–64 行）渲染；**非 embedded 全量视图分支（第 197–205 行之后）缺失对应 ChartTableCard**。结果：在完整 Section 页面看 KR 时，等级价格趋势图不出现。 | 在 ChainSection 的 `countryPrices` 卡片（第 205 行）之后，补一个 `v-if="hasGradePrices"` 的 `ChartTableCard`（与 embedded 分支第 57–64 行一致：title「韩牛等级价格趋势（KREI）」、`:option="gradePricesOption"`、`:meta="gradePricesMeta"`、height 360px）。 | Archi（已主理人核实） |
| 2 | 🟡中 | 死代码 / 未接线 | `country-aggregator.ts:423` + 全部 Section 组件 | `extractDomesticTrade(countryId, allTables)` 已写入 `extended.domesticTrade`（TradeFlowItem[]），但**前端没有任何 Section 组件引用 `extended?.domesticTrade`**，数据被提取却从未可视化。 | 二选一：① 在 `CountryTradeSection` 或 `CountryDownstreamSection` 中接线渲染（数据已就绪）；② 若确认不需要，移除 `extractDomesticTrade` 调用与类型字段，避免死代码。 | Archi（已主理人核实） |

---

## 🏗️ 架构影响评估（数据层 vs 视图层）

- **数据层（后端 → extractor → aggregator）完全健康**：科迪逐表逐列核对了 6 国 12+ 张表与 5 个新 extractor（extractCountryPriceSeries / extractGradePrices / extractRegionalBreakdown / extractCategoryBreakdown / extractDomesticTrade），结果：
  - 表名一致性（20+ 处）：全部匹配，无前缀错位。
  - 列名一致性（50+ 处）：`price_jpy_per_kg`、`price_krw_per_kg`、`grade`、`state`、`province`、`category`、`species`、`head_count`、`value_usd/jpy/zar`、`quantity_kg` 等全部匹配。
  - `fetcher.ts` 表名 key 规则：本国表用裸表名、跨源表用 `cattle_${sourceDb}__${tableName}`，extractor 引用方式与之完全一致。
  - 兜底安全：`india_production` 无 `species` 列，但 `extractCategoryBreakdown` 用 `r.category \|\| r.species \|\| '未分类'` 兜底；`japan_imports` 用 `origin` 列与 `value_jpy` 字段，前端均正确处理。**无需修复。**
- **视图层（Section 组件）存在接线缺口**：23 项接线正确（含 countryPrices JP/KR、regionalBreakdown MX/IN/ZA、categoryBreakdown 6 国、trade.partners 6 国、gradePrices embedded 分支等），但第 1、2 项缺陷集中在"extended 字段 → 图表"的最后一步渲染。

## 🧪 测试覆盖评估

- 历史记录：`tsc` 编译零新增错误（既有 ECBasicOption|null 告警为存量，与本变更无关）。
- **关键盲区**：第 1 项缺陷（gradePrices 仅在 embedded 渲染）属于"双分支不一致"，TypeScript 无法捕获（computed 与 import 均存在，仅模板分支漏写），需靠人工/e2e 覆盖。
- 建议补充：针对各 Section 的 `embedded` / 非 `embedded` 双分支渲染做一致性断言，确保 extended 字段在两种视图下都被消费。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 在 `CountryDownstreamSection.vue` 非 embedded（ChainSection）分支补 gradePrices ChartTableCard，与 embedded 分支（57–64 行）保持一致 | 前端 / 主理人 | P0 | 本会话 |
| 2 | 决策 `domesticTrade`：接线渲染（Trade/Downstream Section）或移除 extractor，避免死代码 | Archi + 前端 | P1 | 本迭代 |
| 3 | 对 6 国做一次运行时烟雾测试（真实 DB → 前端图表），确认无空图、无双分支漏图 | 测试（Tessa） | P1 | 本迭代 |
| 4 | 补充 e2e/集成测试，断言各 Section 在 embedded 与非 embedded 下 extended 字段均被渲染 | 测试（Tessa） | P2 | 下迭代 |

---

## ⚠️ 待完善 / 已知局限

- 本次为**静态一致性审计**，未跑真实数据库驱动的端到端渲染（运行时数据为空时图表会按 `v-if` 隐藏，无法仅靠静态分析确认"有数据即出图"）。
- `domesticTrade` 是否为当初规划的"第 6 类可视化"存在歧义：原始 6 个缺口中"6 国出口目的地"由 `trade.partners`（extractTradePartners）承担， domesticTrade 可能是额外 extractor 但未接线，也可能是冗余。需产品/架构确认意图。
- 既有 `ECBasicOption \| null` 类型告警与本变更无关，不计入本次缺陷。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：`6国后端数据库schema与前端extractor一致性审计报告` —— 涵盖 6 国 DDL 表名/列名、fetcher.ts key 规则、5 个 extractor 逐字段对照，结论：全部匹配、零不一致。
- Archi（架构师）原始产出：`6国前端Section组件图表渲染条件审计报告` —— 涵盖 Downstream/Upstream/Midstream/Trade 四组件 v-if 条件、aggregator extended 字段映射、类型定义，提出 2 项缺陷（gradePrices 双分支不一致、domesticTrade 未接线）。
- 主理人（Zhen）核实：已 Read `CountryDownstreamSection.vue` 模板（embedded 1–64 行 / ChainSection 150–239 行）与 Grep `domesticTrade` 全 src 引用，确认两项缺陷属实。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
