# EU Tab 图表缺陷修复与中文化报告

**日期**：2026-08-02 **工作流**：定向缺陷修复 + 国际化（非标准 SOP，依据用户明确指令与上轮 AskUserQuestion 决策实施） **参与成员**：主理人甄宇航（Zhen）· 工程督导 —— 直接实施（基于上轮根因分析 + 用户决策：价格指数保留 112 条细线做完整中文码表、卡片改名"欧盟牛肉产量"）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：完成 EU Tab 三处问题修复——产量趋势图归零 bug（🔴严重）、农产品价格指数全中文码表、Comext 出口系列中文标签。
- 严重度分布：🔴严重 1 项 / 🟠高 0 项 / 🟡中 2 项 / 🟢低 0 项
- 阻塞 / 非阻塞：非阻塞；前端改动 `vue-tsc` 类型检查通过（仓库另有 4 个与本任务无关的既有类型错误，见"待完善"）。
- 关键依赖：产量归零修复依赖**后端新端点上线**；Comext"HS6 产品"因底层数据仅带 COMEXT 章节标签，当前退化为单一系列。

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                  |
| ---------- | --------------------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（功能修复完成；依赖后端新端点部署 + 2 处数据/命名局限） |
| 阻塞项数量 | 0                                                                     |
| 关键行动项 | 4 条（见下方行动清单）                                                |
| 建议下一步 | 部署后端新端点 `/europe/beef-prod/yearly` 并回归验证 EU Tab           |

---

## 🔧 修复明细

### 1. 牧区面积趋势（现"欧盟牛肉产量"）数据全为 0 —— 🔴严重

**根因（采样截断）**

- `euro_meat_prod` 为 **515,337 行**大表，前端 `LARGE_TABLE_SAMPLE` 仅按 rowid 采样 **2000 行**。
- 其中 `meat_zh='牛肉总计'` 共 **58,927 行**，rowid 散布在整个表（1–514,867），采样后近年份（1971–2025）几乎没有 `牛肉总计` 行。
- `extractSlaughterProduction` 的 europe 分支对每年做 `prodByYear.get(year)`，采样缺失 → 整条产量曲线为 0（屠宰线正常，仅产量归零）。
- 已用 Python 复刻抽取逻辑并跑全量数据验证：全量时产量全非零，证明抽取逻辑正确，问题确为采样截断。

**修复方案**

1. **后端**：`sample_data.py` 的 `europe_router` 新增 `GET /europe/beef-prod/yearly`，在 DB 层直接 `GROUP BY year SUM(value) WHERE meat_zh='牛肉总计'`，返回约 **63 行**（1964–2026）EU27 汇总，彻底规避采样截断。
2. **前端 API**：`cattle-global.ts` 新增 `SAMPLE_EUROPE_BEEF_YEARLY` 常量 + `sampleEuropeBeefProdYearly()`。
3. **前端 fetcher**：`fetchCountryTables` 对 `europe` 额外拉取该端点，写入 `tables['euro_beef_prod_yearly']`（复用 `euro_meat_prod` 清洗器，`year`→`date` 规范化）。
4. **前端抽取器**：`extractors-core.ts` europe 分支优先读取 `euro_beef_prod_yearly`（已为 EU27 年度汇总）计算 `production`，缺失时回退旧逻辑。
5. **命名修正**：卡片标题由"牧区面积趋势"改为"**欧盟牛肉产量**"（数据本质是 EU27 牛肉产量吨数，原名称误导；用户决策确认改名）。

**涉及文件**：`backend/.../api/sample_data.py`、`src/api/market/cattle-global.ts`、`src/utils/cattle-global/fetcher.ts`、`src/utils/cattle-global/extractors-core.ts`、`src/views/.../CountryUpstreamSection.vue`

### 2. EU 农产品价格指数 图示 / tooltip 中文 —— 🟡中

**根因**：`euroPriceIndexOption` 直接用 `d.item`（Eurostat `a*M` 代码，如 `AM011100`）作系列名，DB 中 `euro_price_idx` 无中文列（112 个 distinct 码）。

**修复**：`CountryUpstreamSection.vue` 新增 `EURO_PRICE_ITEM_ZH`（**112 条 `a*M`→中文**完整映射，覆盖全库 112 个 distinct 码），系列名改为 `EURO_PRICE_ITEM_ZH[cat] || cat`，图例与 tooltip 同步中文化。保留全部 112 条细线（按用户决策"完整中文码表"）。

**已知局限**：章节 **07–14** 的末级名称依 Eurostat APRI 农业产出价格指数分类推断，代码注释已标注，建议后续对照 Eurostat 官方 item 标签复核。

### 3. EU 牛肉出口按 HS6 产品 图示 / tooltip 中文 —— 🟡中

**根因**：`comext_beef_trade` **无 HS6 列**，`product` 实际值仅 `'Food, drinks and tobacco'`（COMEXT 产品章节标签）；`extractComextTrade` 的 `hs6NameMap` 以 HS6 编码为键，命中不了 → 显示英文单一系列。

**修复**：`extractors-extended.ts` 的 `hs6NameMap` 增加 `'Food, drinks and tobacco': '食品、饮料与烟草'`。

**已知局限**：底层数据仅携带 COMEXT 章节标签，无 HS6 子项，故"按 HS6 产品"当前退化为**单一系列**；如需真实 HS6 细分，需补 ETL 写入 HS6 编码列（见行动清单 #3）。

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 部署后端新端点 `/europe/beef-prod/yearly` 并重启 API，回归 EU Tab 产量趋势图（确认不再为 0） | 后端 / SRE | P0 | 部署当日 |
| 2 | 复核 `EURO_PRICE_ITEM_ZH` 章节 07–14 末级名称与 Eurostat 官方 item 标签一致性 | 数据 / 前端 | P1 | 本周内 |
| 3 | 评估 `comext_beef_trade` 是否补 HS6 编码列，以实现真实 HS6 产品细分 | 数据工程 | P2 | 下个迭代 |
| 4 | 修复仓库既有 4 个 type-check 错误（2 处 `updateFrequency` 类型 + 1 处测试类型），与本任务无关但阻塞 CI | 前端 | P1 | 本周内 |

---

## ⚠️ 待完善 / 已知局限

- **仓库既有 4 个 type-check 错误**（与本任务无关，未处理以免范围蔓延）：
  - `src/utils/cattle-global/__tests__/date-filter.test.ts(254)` 测试类型不匹配 `Record<string, any[]>`
  - `CountryDownstreamSection.vue(458)` / `CountryTradeSection.vue(603)` / `use-country-downstream-charts.ts(312)`：`updateFrequency` 不在 `PriceSeries` 类型上（疑似 `PriceSeries` 类型定义近期移除该字段，属既有结构性问题）。
- 价格指数中文码表 07–14 章节末级为推断。
- Comext 数据无 HS6 粒度，出口图退化为单一系列。

---

## 📚 数据来源 & 成员产出索引

- **根因分析（主理人）**：数据库实测
  - `euro_meat_prod`：515,337 行；`meat_zh='牛肉总计'` 58,927 行、63 个 distinct 年份（1964–2026）；抽样 `GROUP BY year SUM` 验证可行。
  - `comext_beef_trade`：仅 1 个 distinct `product` = `'Food, drinks and tobacco'`，无 HS6 列。
  - `euro_price_idx`：`price_item_es` 112 个 distinct `a*M` 码，无中文列。
- **代码改动索引（主理人直接实施）**：
  - `backend/src/apps/crawler/cattle_global/api/sample_data.py` —— 新增 `europe_beef_production_yearly` 端点
  - `src/api/market/cattle-global.ts` —— `SAMPLE_EUROPE_BEEF_YEARLY` + `sampleEuropeBeefProdYearly()`
  - `src/utils/cattle-global/fetcher.ts` —— europe 拉取并注入 `euro_beef_prod_yearly`
  - `src/utils/cattle-global/extractors-core.ts` —— europe 产量优先用年度聚合表
  - `src/utils/cattle-global/extractors-extended.ts` —— `hs6NameMap` 补 COMEXT 章节标签
  - `src/views/market-analysis/cattle-global/components/sections/CountryUpstreamSection.vue` —— 112 条中文码表 + 卡片改名

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
