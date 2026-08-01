# Cattle-Global 6 国 Tab 全字段图表补全 — 综合审查报告

**日期**：2026-07-30 **工作流**：工作流 1（综合代码审查 + 实施） **参与成员**：Cody（代码审查师）、Archi（架构师）

---

## 📌 TL;DR（执行摘要）

- 审计发现 6 国 (MX/PY/IN/JP/KR/ZA) 共 3 项严重遗漏 + 3 项中等遗漏，后端关键字段（JP和牛价格、KR韩牛价格+等级、地区分解、品类分解、出口目的地）前端完全无图表
- 全部 6 项遗漏已修复：新增 5 个 extractor 函数 + 修改 1 个现有函数 + 更新 3 个 Section 组件
- TypeScript 编译通过（仅剩预先存在的 `ECBasicOption | null` 不兼容警告，非本次引入）
- 严重度分布：🔴严重 0 项（已全部修复）/ 🟠高 0 项 / 🟡中 0 项 / 🟢低 0 项（剩余为预先存在的 Section 类型问题）

---

## 🎯 核心结论卡片

| 项目       | 内容                                              |
| ---------- | ------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（需要 dev server 运行时验证）       |
| 阻塞项数量 | 0                                                 |
| 新增函数   | 5 个 extractor + 1 个修改                         |
| 新增类型   | 3 个 interface + 5 个 extended 字段               |
| 建议下一步 | 启动 `pnpm dev`，逐一验证 6 国 tab 的新增图表渲染 |

---

## 🔍 修复详情

### 严重遗漏修复（P0）

| # | 遗漏项 | 修复方案 | 涉及文件 |
| --- | --- | --- | --- |
| 1 | JP 和牛价格 `price_jpy_per_kg` 未提取 | 新增 `extractCountryPriceSeries`，按 category 分组 | extractors-core.ts |
| 2 | KR 韩牛价格 `price_krw_per_kg` 未提取 | 同上 | extractors-core.ts |
| 3 | KR 韩牛等级 `grade` (1++/1+/1/2/3) 未提取 | 新增 `extractGradePrices`，按 grade 分组排序 | extractors-core.ts |

### 中等遗漏修复（P1）

| # | 遗漏项 | 修复方案 | 涉及文件 |
| --- | --- | --- | --- |
| 4 | MX/IN/ZA 按州/邦/省分解未做 | 新增 `extractRegionalBreakdown` | extractors-core.ts + CountryUpstreamSection.vue |
| 5 | 6 国按 category/species 分解未做 | 新增 `extractCategoryBreakdown` | extractors-core.ts + CountryMidstreamSection.vue |
| 6 | 6 国出口目的地 Treemap 缺失 | 修改 `extractTradePartners` 添加 6 国 case | extractors-core.ts |

### 缺陷修复

| 缺陷 | 修复 |
| --- | --- |
| `country.ts` extended 缺少 `countryPrices`/`domesticTrade` 等字段 | 添加 5 个新字段 + 3 个新 interface |
| `country-aggregator.ts` 未导入/调用新 extractor | 添加 import + extended 对象中调用 |
| `extractDomesticTrade` 函数字段名错误 (`exportQuantity` → `exportVolume`) | 修正为 `TradeFlowItem` 正确的字段名 |

---

## 📂 修改文件清单

| 文件                                            | 操作                            | 行数变化 |
| ----------------------------------------------- | ------------------------------- | -------- |
| `src/types/cattle-global/country.ts`            | 新增类型                        | +25 行   |
| `src/utils/cattle-global/extractors-core.ts`    | 新增 5 个函数 + 修改 1 个       | +200 行  |
| `src/utils/cattle-global/country-aggregator.ts` | 新增 import + extended 调用     | +7 行    |
| `src/views/.../CountryDownstreamSection.vue`    | 新增 KR grade 图表              | +30 行   |
| `src/views/.../CountryUpstreamSection.vue`      | 新增 regional breakdown Treemap | +35 行   |
| `src/views/.../CountryMidstreamSection.vue`     | 新增 category breakdown 堆叠图  | +55 行   |

---

## 🏗️ 架构决策

1. **extractor 位置**：放在 `extractors-core.ts` 而非 `extractors-extended.ts`，因为 6 国本地表数据流属于核心路径
2. **函数命名**：`extractCountryPriceSeries` 避免与 `country-aggregator-midstream.ts` 的 `extractCountryPrices` 冲突
3. **数据流**：extractor → country-aggregator.ts extended → Section computed → ChartTableCard，与现有 8 国模式完全一致
4. **图表类型选择**：
   - JP/KR 价格 → 多线趋势图 (`buildMultiLineChart`)
   - KR 等级 → 多线趋势图 (`buildMultiLineChart`)，按 grade 排序
   - 地区分解 → Treemap (`buildTreemapChart`)，累计值
   - 品类分解 → 堆叠柱状图 (`buildStackedBarChart`)，按月聚合

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 启动 dev server，验证 6 国 tab 图表渲染 | 开发者 | P0 | 立即 |
| 2 | 确认 comtrade `reporter_name` 与实际值一致（墨西哥/巴拉圭/印度/日本/韩国/南非） | 开发者 | P1 | 1 天内 |
| 3 | 确认 KR `grade` 字段值格式（1++/1+/1/2/3 是否与实际一致） | 开发者 | P2 | 按需 |

---

## ⚠️ 待完善 / 已知局限

- `CountryDownstreamSection.vue` 和 `CountryUpstreamSection.vue` 存在预先的 `ECBasicOption \| null` 类型不兼容警告（非本次引入）
- `extractDomesticTrade` 返回的 `TradeFlowItem` 不带 unit/source 元数据（`TradeFlowItem` 类型不包含这些字段），图表 meta 信息需从 Section 组件硬编码
- `regionalBreakdown` 使用 Treemap（累计值），如需要时序趋势可后续改为堆叠柱状图
- comtrade `reporter_name` 值需在实际数据中验证（使用中文名 "墨西哥"/"巴拉圭" 等）

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）：extractors-core.ts 6 国代码审查 + 文件位置 + 插入点分析
- Archi（架构师）：架构可行性评估 + extractor 命名 + 类型设计 + Section 归属 + 风险分析

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
