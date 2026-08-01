# 加拿大 Tab — 后端有字段但前端未做图的字段盘点

**日期**：2026-07-30 **工作流**：专项分析（字段覆盖缺口） **参与成员**：Explore Agent（前后端全链路探索）

---

## 📌 TL;DR（执行摘要）

- 加拿大 tab 后端聚合数据 `CountryAggregatedData` 中，有 **7 个字段已填充数据但前端没有任何图表消费**
- 另有 **1 个字段（`inventoryByCountry`）有数据但仅 Australia 使用，加拿大未用**
- 另有 **1 个字段（`canadaLivestockValue`）设计上永远为空**（数据在 `price.multiLine` 中），不算遗漏
- 最值得优先补图的：`foragePriceUsd`（S1 饲料段可直接加）、`overview.kpis`（全局 KPI 卡片）、`price.ohlc`（加拿大牛肉期货 K 线）

---

## 🎯 核心结论卡片

| 项目       | 内容                                                     |
| ---------- | -------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（功能可用，但数据利用不充分）              |
| 未用字段数 | 7 个（已填充）+ 1 个（仅别国用）                         |
| 可立即补图 | 4 个高价值字段                                           |
| 建议下一步 | 优先补 `foragePriceUsd` → `overview.kpis` → `price.ohlc` |

---

## 🔍 字段覆盖缺口清单

### 已填充但完全未使用（7 个）

| # | 字段路径 | 数据类型 | 数据内容 | 建议图表 | 建议位置 |
| --- | --- | --- | --- | --- | --- |
| 1 | `data.extended.foragePriceUsd` | `PriceSeries[]` | FAO 饲料原料 USD/tonne（玉米/大豆/小麦/大麦/燕麦/高粱 6 线） | 多折线图 | S1 饲料段 ForageSection |
| 2 | `data.overview.kpis` | `KpiItem[]` | 加拿大关键指标（出口额 + 国家专属 KPI） | KPI 统计卡片行 | 页面顶部 / 各链段顶部 |
| 3 | `data.price.prices` | `PricePoint[] \| null` | 下游牛肉价格趋势（date, value） | 单折线图 | S4 消费段 CountryDownstreamSection |
| 4 | `data.price.ohlc` | `OHLCPoint[]` | 开盘/最高/最低/收盘价 | K 线图（Candlestick） | S4 消费段或独立价格段 |
| 5 | `data.price.calendarHeatmap` | `CalendarHeatmapPoint[]` | 按日期的价格热度 | 日历热力图 | S4 消费段 |
| 6 | `data.production.area` | `PricePoint[]` | 牧区面积年度变化 | 面积折线图 | S2 养殖段或 S3 屠宰段 |
| 7 | `data.production.weekly` | `ProductionItem[]` | 周度产量数据 | 周度折线图 | S3 屠宰段 |

### 有数据但仅其他国家使用（加拿大未用）

| # | 字段路径 | 数据类型 | 数据内容 | 建议图表 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 8 | `data.midstream.inventoryByCountry` | `Array<{date, geo, head}>` | 加拿大 13 省存栏量 | 堆叠柱状图（13 省 × 年度） | Australia 已用此字段做"屠宰按州"，加拿大可做"存栏按省" |

### 设计上永远为空（不算遗漏）

| # | 字段路径 | 原因 |
| --- | --- | --- |
| — | `data.extended.canadaLivestockValue` | `extractCanadaLivestockValue` 硬编码返回 `[]`，注释"已在 extractMultiLinePrices 中处理"。数据在 `price.multiLine` 中 |

---

## 📊 各字段详情

### 1. `data.extended.foragePriceUsd` — 饲料原料价格（USD/吨）

**数据来源**：FAO 价格表，过滤 `area='Canada'`, `element='Producer Price (USD/tonne)'`

**数据结构**：6 条 PriceSeries 线（玉米 Maize / 大豆 Soya beans / 小麦 Wheat / 大麦 Barley / 燕麦 Oats / 高粱 Sorghum）

**当前状态**：

- ForageSection.vue 只渲染了 `foragePricePpi`（PPI 指数图），**完全没有渲染 `foragePriceUsd`**
- 模板中没有任何 `v-if` 或图表组件消费这个字段
- 其他拉美国家（巴西/阿根廷）的独立 Dashboard 使用自己顶层 `data.foragePriceUsd`，不走 `extended.foragePriceUsd`

**建议**：在 ForageSection.vue 中加一张"加拿大饲料原料价格（USD/吨）"多折线图，与已有的 PPI 指数图形成互补（一个看趋势，一个看绝对价格）。

---

### 2. `data.overview.kpis` — KPI 统计卡片

**数据来源**：`extractKpis()` 在所有国家调用

**数据结构**：`KpiItem[]`，每项含 label / value / trend / unit

**当前状态**：在 cattle-global 的任何 Vue 组件或 composable 中都**没有引用** `overview.kpis`。仅测试文件中有引用。

**建议**：在 CountryDashboard 或各链段顶部加一行 KPI 统计卡片，展示加拿大核心指标（如牛肉出口额、存栏总量、屠宰量等）。

---

### 3. `data.price.prices` — 下游价格趋势

**数据来源**：与 `overview.priceTrend` 调用同一个 `extractPriceTrend` extractor

**数据结构**：`PricePoint[]`（date, value）

**当前状态**：在 aggregator 中填充（country-aggregator.ts:192-195），但**没有任何组件消费**。它与 `overview.priceTrend` 是重复数据。

**建议**：如果确实与 `priceTrend` 完全重复，考虑移除该字段以减少数据传输量。如果不重复（不同时间粒度或数据源），则应在 S4 消费段加折线图。

---

### 4. `data.price.ohlc` — OHLC K线数据

**数据来源**：`extractOhlc()` 在所有国家调用

**数据结构**：`OHLCPoint[]`（date, open, high, low, close）

**当前状态**：**完全无消费者**。美国期货 K 线图（FuturesKlineChart.vue）使用独立 composable `use-futures-charts.ts`，有自己的数据源。巴西 K 线图使用巴西专属 continuous 数据。通用的 `data.price.ohlc` 从未被渲染。

**建议**：为加拿大添加牛肉期货/现货 K 线图。如果加拿大没有合适的期货数据源，考虑让 extractor 对加拿大返回空数组以减少数据传输。

---

### 5. `data.price.calendarHeatmap` — 日历热力图

**数据来源**：`extractCalendarHeatmap()` 在所有国家调用

**数据结构**：`CalendarHeatmapPoint[]`（date, value）

**当前状态**：**完全无消费者**。全局搜索无任何引用。

**建议**：如果数据质量好（日期覆盖全），可做一张牛肉价格日历热力图展示季节性。否则考虑移除该字段以精简数据。

---

### 6. `data.production.area` — 牧区面积

**数据来源**：`extractProductionArea()` 在所有国家调用

**数据结构**：`PricePoint[]`（date, value）

**当前状态**：**完全无消费者**。

**建议**：在 S2 养殖段加一张"加拿大牧区面积变化"面积折线图，与存栏量图呼应。

---

### 7. `data.production.weekly` — 周度产量

**数据来源**：`extractWeekly()` 在所有国家调用

**数据结构**：`ProductionItem[]`

**当前状态**：**完全无消费者**。

**建议**：在 S3 屠宰段加一张"加拿大周度屠宰量"折线图，比年度数据更细粒度。

---

### 8. `data.midstream.inventoryByCountry` — 各省存栏

**数据来源**：`extractInventoryByCountry()` 对所有国家调用，过滤 `Livestock='Total cattle'`, `GEO != 'Canada'`（取 13 省数据）

**数据结构**：`Array<{date, geo, head}>`

**当前状态**：仅在 `use-slaughter-charts.ts:323` 用于 Australia（card key `au5` "澳大利亚屠宰按州"）。加拿大数据已填充但未使用。

**建议**：在 S3 屠宰段加一张"加拿大各省存栏量"堆叠柱状图，展示 13 省年度存栏分布。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 说明 |
| --- | --- | --- | --- | --- |
| 1 | S1 饲料段补 `foragePriceUsd` 多折线图 | 前端开发 | P1 | 数据现成，加一张图即可，与已有 PPI 图互补 |
| 2 | 页面顶部补 `overview.kpis` 统计卡片行 | 前端开发 | P1 | 提升页面信息密度，其他模块已有类似模式可参考 |
| 3 | S4 消费段补 `price.ohlc` K 线图 | 前端开发 | P2 | 需确认加拿大是否有期货数据，若无则考虑去掉该字段 |
| 4 | S4 消费段补 `data.price.prices` 折线图（或移除重复字段） | 前端开发 | P2 | 先确认是否与 `priceTrend` 完全重复 |
| 5 | S3 屠宰段补 `production.weekly` 周度产量图 | 前端开发 | P3 | 需确认加拿大周度数据质量 |
| 6 | S2 养殖段补 `production.area` 牧区面积图 | 前端开发 | P3 | 需确认数据来源可靠性 |
| 7 | S3 屠宰段补 `inventoryByCountry` 各省存栏堆叠图 | 前端开发 | P3 | 参考 Australia "屠宰按州" 实现 |
| 8 | 评估 `price.calendarHeatmap` 数据质量，决定补图或移除 | 前端+后端 | P3 | 需先验证数据覆盖度 |

---

## ⚠️ 待完善 / 已知局限

- 本报告基于代码静态分析，未实际运行 API 查看真实响应数据。部分字段可能在实际响应中为空（如 `production.weekly` 对加拿大的数据质量未知）
- `data.price.prices` 与 `overview.priceTrend` 的关系需要进一步确认（是否完全重复、是否不同时间粒度）
- `data.price.ohlc` 对加拿大是否真的有意义的期货数据需要验证，否则应让 extractor 对加拿大返回空
- `aafc_supply_glance` 表后端已采集但前端完全没有 extractor，可能是更重要的遗漏（月度供需快照）

---

## 📚 数据来源 & 探索索引

- 前端类型定义：`src/types/cattle-global/country.ts`（`CountryAggregatedData` 接口）
- 数据聚合：`src/utils/cattle-global/country-aggregator.ts`
- 核心提取器：`src/utils/cattle-global/extractors-core.ts`
- 扩展提取器：`src/utils/cattle-global/extractors-extended.ts`
- 饲料段组件：`src/views/market-analysis/cattle-global/components/forage/ForageSection.vue`
- 养殖段组件：`src/views/market-analysis/cattle-global/components/sections/CountryUpstreamSection.vue`
- 屠宰段组件：`src/views/market-analysis/cattle-global/components/sections/CountryMidstreamSection.vue`
- 消费段组件：`src/views/market-analysis/cattle-global/components/sections/CountryDownstreamSection.vue`
- 出口段组件：`src/views/market-analysis/cattle-global/components/sections/CountryTradeSection.vue`
- 消费段 composable：`src/views/market-analysis/cattle-global/composables/use-country-downstream-charts.ts`
- 产量 composable：`src/views/market-analysis/cattle-global/composables/use-production-charts.ts`
- 中游 composable：`src/views/market-analysis/cattle-global/composables/use-midstream-cards.ts`
- 后端采集器：`backend/src/apps/crawler/cattle_global/infrastructure/collectors/canada_collector.py`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
