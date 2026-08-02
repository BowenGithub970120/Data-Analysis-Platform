# 数据流一致性审计报告 · cattle-global 新西兰 Tab

**日期**：2026-08-02 **工作流**：工作流 1（综合代码审查 — 数据流一致性审计分支） **参与成员**：Cody（代码审查师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：**后端新西兰数据未 100% 在前端对应 section 作图**，约 80% 维度已覆盖（周度屠宰、存栏、饲料、贸易全部有图）。
- 严重度分布：🔴严重 0 项 / 🟠高 2 项 / 🟡中 0 项 / 🟢低 2 项
- 阻塞 / 非阻塞：**无部署级阻塞**，但有 1 个真实 bug（年度屠宰/产量缺失）+ 1 个"已提取未渲染"维度缺口需要补齐。
- 关键缺口：① `extractors-core.ts:503` 的 `type==='Cattle'` 过滤在 NZ 库命中 0 行（DB 实测无该字面量），导致 `overview.slaughterProduction` 为空、S3 `b1` 屠宰产量趋势缺失；② `inventoryByCategory` 已提取但通用 NZ section 从不渲染。

---

## 🎯 核心结论卡片

| 项目 | 内容 |
| --- | --- |
| 整体评级 | 🟡 有条件通过（核心数据已覆盖，存在 2 个高优先级缺口） |
| 阻塞项数量 | 0（无阻断发布的硬阻塞；GAP-1/GAP-2 为功能性缺口，建议尽快修复） |
| 关键行动项 | 3 条（1 个 bug 修复 P0 + 1 个渲染补全 P1 + 1 个可选增强 P2） |
| 建议下一步 | 优先修复 `extractSlaughterProduction` 的 NZ 类型过滤 bug，并补一个针对 NZ 数据的单测防止回归 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 正确性(Bug) | extractors-core.ts:503 | `extractSlaughterProduction` 过滤 `r.type === 'Cattle' && r.category === 'Main'`，但 `nz_weekly_slaughter.type` 实际值为 Steer/Heifer/Cow/Bull/Bobby Veal/Total Beef 等，**无字面量 'Cattle'**；DB 实测 `type='Cattle' AND category='Main'` = 0 行，而 `category='Main'` 含牛类共 420 行真实数据 | NZ 分支改为按真实 cattle type 集合过滤（与 `extractNzSlaughterByType` 口径一致），或复用其聚合结果；删除对 `'Cattle'` 的误判 | Cody |
| 2 | 🟠高 | 可维护性(未渲染) | CountryMidstreamSection.vue（通用段） | `midstream.inventoryByCategory`（nz_livestock 按牛类别拆分）已在 `extractInventoryByCategory`(extractors-core.ts:1546) 成功提取，但通用 NZ section 从未渲染该字段；该字段仅被 AU/US 专属组件（`AustraliaLiveCattleComposite.vue:27,86`、`UsdaInventorySection.vue:5,51`）消费 | 在通用 `CountryMidstreamSection` 增加"按类别存栏"卡片；或若确认 NZ 不需要，加显式注释说明以避免误判为遗漏 | Cody |
| 3 | 🟢低 | 设计决策 | CountryUpstreamSection.vue:11 / CountryDownstreamSection.vue:25,213 | 价格系列（S2 国际价格趋势、S4 多线价格）对 NZ 显式排除并展示空状态——NZ 无价格数据源，属设计决策 | 维持现状；建议在 UI 文案标注"新西兰暂无价格源"以正向说明 | Cody |
| 4 | 🟢低 | 增强项 | extractors-extended.ts（FAO） | FAO NZ 的肉牛/牛肉价格（'Meat of cattle...' 33 行）与原料奶价格（'Raw milk of cattle' 34 行）未提取——当前 FAO 表仅用于饲料(Forage) | 若产品需要"新西兰牛肉价格"，可新增 extractor 消费该部分；当前非阻塞 | Cody |

---

## 🏗️ 架构影响评估

- 新西兰数据通过**通用国家链路** `createGenericCountrySections(NEW_ZEALAND)` 渲染，与 AU/US 的"专属组件"模式不同，因此 `inventoryByCategory` 这类"仅被专属组件消费"的字段在 NZ 通用段天然落空——这是架构分叉导致的覆盖盲区，需在通用段补渲染或统一契约。
- `country-aggregator.ts` 对 NZ 做了多处显式特判：`aggregateCountryData('new_zealand')` 中价格置 null（:280）、扩展字段 `nzSlaughterByType`( :351 ) / `nzSlaughterByTypeAndArea`( :380 )。这些特判分散在前端聚合层，**建议沉淀一份"NZ 数据契约文档"**，明确哪些维度有/无，避免后续每次审计都靠逐字段追溯。
- 跨源数据（COMTRADE 贸易、FAO 饲料）对 NZ 覆盖良好，无架构层面的串源风险。

---

## 🧪 测试覆盖评估

- **本次 bug（GAP-1）未被任何测试捕获**：`extractSlaughterProduction` 缺少针对 NZ 输入的断言，导致 `type==='Cattle'` 误判长期潜伏。
- 建议补充单测：
  - `extractSlaughterProduction` 以 NZ `nz_weekly_slaughter`（category='Main'，含 Steer/Heifer/Cow/Bull/Total Beef）为输入，断言返回非空数组；
  - `aggregateCountryData('new_zealand')` 断言 `overview.slaughterProduction.length > 0`。
- 现有 `test-debt-country-aggregator` 相关债项应同步纳入该用例。

---

## 📊 后端维度 ↔ 前端作图覆盖映射（核心取证）

| # | 后端数据维度 | 来源(表.列 / API字段) | 前端是否作图 | 对应前端 section/图表 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 1 | 周度屠宰(按类型) | nz_weekly_slaughter → extended.nzSlaughterByType | ✅ 是 | S3 `nz1` 周度屠宰(多线) | 正确提取(area='National') |
| 2 | 周度屠宰(类型×地区) | nz_weekly_slaughter → extended.nzSlaughterByTypeAndArea | ✅ 是 | S3 `nz2` NZL 周度屠宰(堆叠) | 正确提取 |
| 3 | 年度屠宰/产量 | nz_weekly_slaughter → overview.slaughterProduction | ❌ 否 | S3 `b1` 缺失 + S2 牧区面积趋势空 | ⚠️BUG(见发现#1) |
| 4 | 存栏总量(全国) | nz_livestock → overview.inventory | ✅ 是 | S3 `b2` 存栏趋势 | 有数据 |
| 5 | 存栏(按地区) | nz_livestock → midstream.inventoryByCountry | ✅ 是 | S3 `ca3` 各省存栏分布 | 19 地区有数据 |
| 6 | 存栏(按类别) | nz_livestock → midstream.inventoryByCategory | ❌ 否 | 通用 NZ section 未渲染 | ⚠️已提取未渲染(见发现#2) |
| 7 | 饲料原料价格(USD) | fao_prices(FORAGE_ITEMS) → extended.foragePriceUsd | ✅ 是 | S1 图1 | Barley/Wheat/Maize/Oats×34年 + Soya |
| 8 | 饲料原料价格(PPI) | fao_prices(FORAGE_ITEMS) → extended.foragePricePpi | ✅ 是 | S1 图2 | 同上 |
| 9 | 进出口贸易流 | comtrade_trade → trade.mixed | ✅ 是 | S5 图1 | COMTRADE NZ 559 行 |
| 10 | 出口目的国 | comtrade_trade_by_partner → trade.partners | ✅ 是 | S5 图2(标题"出口目的国 Top 15（新西兰 2024）") | COMTRADE NZ 728 行 |
| 11 | 净出口额 | comtrade → trade.netTrade | ✅ 是 | S5 图3 | 由 trade.mixed 衍生 |
| 12 | 国际牛肉价格趋势 | — (NZ 无价格源) | ❌ 否 | S2/S4 显式排除→空状态 | 🟢设计如此 |
| 13 | 肉牛/牛肉 FAO 价格 | fao_prices(area='New Zealand') | ❌ 否 | 无 extractor 提取 | 🟢设计(可增强) |
| 14 | 原料奶价格 | fao_prices(area='New Zealand') | ❌ 否 | 无 extractor 提取 | 🟢设计(可增强) |

> 验证：关键结论已用 Python+sqlite3 在 `cattle_new_zealand.db` / `cattle_fao.db` 真实查询复核（type 去重、`type='Cattle'` 命中 0 行、`category='Main'` 420 行、FAO NZ 饲料谷物与肉类价格行数）。本次为**只读审计，未修改任何文件**。

---

## ✅ 行动清单（按优先级排序，至少 3 条具体可执行项）

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 修复 `extractors-core.ts:503` 的 NZ 类型过滤：将 `type==='Cattle'` 改为按真实 cattle type 集合（Steer/Heifer/Cow/Bull/Total Beef 等，与 `extractNzSlaughterByType` 口径一致）过滤 `category='Main'`，使 `overview.slaughterProduction` 非空，恢复 S3 `b1` 与 S2 牧区面积趋势 | 前端开发（Cody 提供修复口径） | P0 | 本周内 |
| 2 | 在通用 `CountryMidstreamSection` 增加"按类别存栏"卡片渲染 `inventoryByCategory`；或若确认 NZ 不需要，加显式注释声明 | 前端开发 | P1 | 下个迭代 |
| 3 | 补充单测：`extractSlaughterProduction` 与 `aggregateCountryData('new_zealand')` 断言 NZ 屠宰数据非空，防止 GAP-1 回归 | 测试（Tessa 跟进） | P1 | 与 #1 同步 |
| 4 | （可选）若产品需要"新西兰牛肉价格"，新增 extractor 消费 FAO NZ 的肉牛/牛肉与原料奶价格 | 前端开发 | P2 | 待产品确认 |

---

## ⚠️ 待完善 / 已知局限

- 本报告仅覆盖 **新西兰 tab**；其余国家 tab（AU/US/BR/AR/UY 等）各有专属组件，未在本审计范围内，可能存在类似的"已提取未渲染"盲区（历史报告中已有 AU/US/UR/阿根廷 等专项审计）。
- 前端"空图表"分两类：设计性显式排除（价格/贸易）、衍生字段为空（b3 分类屠宰量因 NZ 无堆叠表，已由 nz1/nz2 周度替代）——均非幽灵图表（无引用后端不存在字段的图）。
- NZ 数据契约目前分散在 `country-aggregator.ts` 多处特判，缺少统一文档。

---

## 📚 数据来源 & 成员产出索引

- Cody（代码审查师）原始产出：完整端到端追溯报告（后端 API `router.py` → `country-aggregator.ts` → `fetcher.ts` → extractors-core/extended → 前端 chain-sections/各 section），含全部文件路径、行号、SQL 复核证据。
- 关键取证文件：
  - 后端入口：`backend/src/apps/crawler/cattle_global/api/router.py`（通用 `/data/{source}/{table}`）
  - 聚合层：`src/utils/cattle-global/country-aggregator.ts`
  - 取数层：`src/utils/cattle-global/fetcher.ts`
  - 提取层：`src/utils/cattle-global/extractors-core.ts` / `extractors-extended.ts`
  - 前端 tab 配置：`src/views/market-analysis/cattle-global/config/tabs.ts`、 `components/dashboard/chain-sections.ts`
  - 前端 section：`ForageSection.vue` / `CountryUpstreamSection.vue` / `CountryMidstreamSection.vue` / `CountryDownstreamSection.vue` / `CountryTradeSection.vue`
  - 真实数据库：`data/cattle_global/cattle_new_zealand.db`、 `cattle_fao.db`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
