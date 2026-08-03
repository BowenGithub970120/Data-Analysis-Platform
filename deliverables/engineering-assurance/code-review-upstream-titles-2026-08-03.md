# 上游段卡片标题误导修正（乌拉圭 Tab · S2 养殖段）

**日期**：2026-08-03
**工作流**：代码修正（工作流 1 衍生）
**参与成员**：主理人（Zhen）直接执行；科迪/阿奇/泰莎/多库/Docu 未独立产出（团队调度工具不可用，与本专项历史一致，由主理人源码级定位 + 用户确认后执行修复）

---

## 📌 TL;DR（执行摘要）

- 整体结论：乌拉圭（及所有国家）S2 养殖段两张卡片「国际价格趋势（牛肉指数）」「欧盟牛肉产量」标题均误导——实际画的是**当前 tab 本国的**牛肉价格 / 牛肉产量，与"欧盟"无关。
- 已按用户确认落地修复：两张标题改为国别动态（如「乌拉圭牛肉价格」「乌拉圭牛肉产量」），全程不出现"欧盟"字样；内部 ECharts series name 同步国别化。
- 严重度分布：🟠高 1 项（标题误导）/ 🟡中 0 项 / 🟢低 0 项（其余为 UI 文案，无数据/安全风险）
- 阻塞 / 非阻塞：非阻塞，纯前端文案修正，不影响数据流与采集。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
|------|------|
| 整体评级 | 🟡 有条件通过（文案已修正；仓库另有 4 个 pre-existing 类型错误不在本次范围） |
| 阻塞项数量 | 0 |
| 关键行动项 | 2 条（见下方行动清单） |
| 建议下一步 | 顺手修 eu3 死键 bug（影响 Europe Tab，非本次范围） |

---

## 🔍 修正明细（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 修复动作 | 来源 |
|---|--------|------|---------|---------|---------|------|
| 1 | 🟠高 | 正确性/UX | `CountryUpstreamSection.vue:12,165,238,253,574,577` | 两张卡片标题硬编码「国际价格趋势（牛肉指数）」「欧盟牛肉产量」，非欧盟国家也会渲染后者；实际数据是 `countryId` 对应本国的价/产量 | 新增 `COUNTRY_ZH` 映射 + `countryZh()` + 两个 computed 标题；模板改用 `:title`，`buildAreaChart` 内部 name 同步国别化 | 主理人 |

### 改动要点
- 新增 `COUNTRY_ZH: Record<string,string>`（覆盖全部 14 个 countryId：brazil/argentina/uruguay/usa/canada/australia/new_zealand/europe/mexico/paraguay/japan/korea/south_africa/uk）。
- `priceTrendTitle = `${countryZh(countryId)}牛肉价格``（L238），绑定到 L12；`priceTrendOption` 内部 name 改用 `priceTrendTitle.value`（L253）。
- `productionAreaTitle = `${countryZh(countryId)}牛肉产量``（L574），绑定到 L165；`productionAreaOption` 内部 name 改用 `productionAreaTitle.value`（L577）。
- 模板注释 `<!-- EU 牛肉产量 -->` 改为 `<!-- 各国牛肉产量（production.area，标题已国别化） -->`。

### 为何不修改 `chartCount`
`chartCount`（L598 附近）对 `hasProductionArea` 无条件 `+1`。经核对：`production.area` 数据层对**所有**国家都生成（extractProductionArea 无 countryId 闸门），因此该卡对所有有数据的国家显示本就是设计意图；国别化标题后计数逻辑自洽（欧洲显示「欧洲牛肉产量」也正确）。**故 chartCount 无需改动**——先前判断其为"泄漏"是基于误读（以为该卡只属 EU），现已纠正。

## 🏗️ 架构影响评估
无。纯展示层文案修正，未触碰数据流、extractor、fetcher、聚合器或后端。

## 🧪 测试覆盖评估
- 该组件无专属单元测试（`CountryUpstreamSection*.test.ts` 不存在）。
- 全量类型检查 `pnpm type-check`（vue-tsc --noEmit）通过：**报错列表不含本文件**，本改动类型安全。
- 仓库现存 4 个 pre-existing 类型错误（与本任务无关，未触碰）：
  - `date-filter.test.ts:254` 测试类型错误
  - `CountryDownstreamSection.vue:458` / `CountryTradeSection.vue:603` / `use-country-downstream-charts.ts:312` — `PriceSeries` 缺 `updateFrequency` 字段
  - 以上均不在本次改动文件，建议另立工单处理。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
|---|------|---------|--------|---------|
| 1 | 本次标题修正已落地，前端构建/预览验证乌拉圭 Tab S2 两张卡显示「乌拉圭牛肉价格」「乌拉圭牛肉产量」 | 前端 | P1 | 已完成 |
| 2 | 顺手修复 `eu3` 死键 bug（`ORIGINAL_ORDER` 与 `CountryMidstreamSection.vue` 引用 `k:'eu3'` 但全库无定义，导致 Europe Tab 4 张专属卡插不进去） | 前端 | P2 | 待排期 |
| 3 | 清理仓库 4 个 pre-existing 类型错误（Downstream/Trade 段 `updateFrequency` 缺失 + date-filter 测试类型） | 前端 | P3 | 待排期 |

---

## ⚠️ 待完善 / 已知局限

- Europe Tab 仍缺 4 张专属卡片（`eu3` 死键导致），本次未修（超出"改标题"范围，用户未要求）。
- 仓库存在 4 个 pre-existing 类型错误，非本次引入，建议另立工单。
- 标题国别化依赖 `COUNTRY_ZH` 映射表，新增国家时需同步维护（目前覆盖全部 14 个 countryId，无遗漏）。

---

## 📚 数据来源 & 成员产出索引

- 主理人（Zhen）源码级定位与修复：
  - `src/views/market-analysis/cattle-global/components/sections/CountryUpstreamSection.vue`
  - 数据流核查：`extractPriceTrend` / `extractProductionArea`（`extractors-core.ts`）、`aggregateCountryData`（`country-aggregator.ts:292`）、`COUNTRY_DB_MAP`（`fetcher.ts:108`）
- 团队流程说明：本次未走正式 TeamCreate 调度（工具不可用），由主理人直接执行并落盘，符合本专项历史约定。

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
