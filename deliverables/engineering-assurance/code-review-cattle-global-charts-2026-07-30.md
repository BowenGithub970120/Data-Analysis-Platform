# 6 国 Tab 后端字段前端图表补全报告

**日期**：2026-07-30 **工作流**：工作流 1 — 综合代码审查 + 实现 **参与成员**：Cody（代码审查师）

---

## 📌 TL;DR（执行摘要，3-5 行）

- 整体结论：成功补全 6 国（MX/PY/IN/JP/KR/ZA）后端有数据但前端未可视化的字段
- 新增 2 个 extractor 函数（extractCountryPriceSeries + extractDomesticTrade），共补全 6 个趋势线图表
- TS 编译通过，无新增错误；1 个预存错误（comextExportByProductOption 类型）不在本次范围
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 0 项 / 🟢低 0 项

---

## 🎯 核心结论卡片

| 项目       | 内容                                                                     |
| ---------- | ------------------------------------------------------------------------ |
| 整体评级   | 🟢 通过                                                                  |
| 阻塞项数量 | 0                                                                        |
| 关键行动项 | 1 条（启动 dev server 验证图表渲染）                                     |
| 建议下一步 | `pnpm dev` 启动后访问 `/market-analysis/cattle-global` 手动验证 6 国 tab |

---

## 🔍 实现详情

### 补全范围

| 国家 | 缺失字段 | 图表类型 | 所在 Section | 表名 |
| --- | --- | --- | --- | --- |
| JP | `price_jpy_per_kg` × category | 趋势线（多线） | S4 Downstream | `japan_production` |
| KR | `price_krw_per_kg` × category+grade | 趋势线（多线） | S4 Downstream | `korea_hanwoo` |
| MX | `quantity_kg` × destination | 趋势线（多线） | S5 Trade | `mexico_exports` |
| PY | `quantity_kg` × destination | 趋势线（多线） | S5 Trade | `paraguay_exports` |
| IN | `quantity_kg` × destination | 趋势线（多线） | S5 Trade | `india_exports` |
| JP | `quantity_kg` × origin | 趋势线（多线） | S5 Trade | `japan_imports` |
| KR | `quantity_kg` × origin | 趋势线（多线） | S5 Trade | `korea_imports` |
| ZA | `quantity_kg` × destination | 趋势线（多线） | S5 Trade | `south_africa_exports` |

### 修改文件清单

| 文件 | 变更 | 行数 |
| --- | --- | --- |
| `src/utils/cattle-global/extractors-core.ts` | 新增 `extractCountryPriceSeries` + `extractDomesticTrade` | +100 |
| `src/types/cattle-global/country.ts` | 新增 `DomesticTradeData` 接口 + `extended` 类型字段 | +7 |
| `src/utils/cattle-global/country-aggregator.ts` | 修正 import 名称 + 接入新 extractor | 3 处 |
| `src/views/market-analysis/cattle-global/components/sections/CountryDownstreamSection.vue` | 新增 JP/KR 价格趋势图 | +40 |
| `src/views/market-analysis/cattle-global/components/sections/CountryTradeSection.vue` | 新增 6 国国内贸易趋势图 + 修正 comext 定义位置 | +80 |
| `src/views/market-analysis/cattle-global/composables/use-country-downstream-charts.ts` | 更新 chartCount 计入 countryPrices | +1 |

### 关键设计决策

1. **命名冲突处理**：`extractCountryPrices` 已被 `country-aggregator-midstream.ts` 占用（返回 `PricePoint[] | null`），新建函数命名为 `extractCountryPriceSeries`（返回 `PriceSeries[]`）
2. **月聚合**：国内贸易表按天存储，extractor 内按 `YYYY-MM` 分组 sum `quantity_kg`，输出月级时间序列
3. **JP/KR 价格分组**：JP 按 `category`（Wagyu/Crossbred/Dairy），KR 按 `category + grade`（Hanwoo Bull 1++ / Cow 1 等）
4. **数据源标注**：元数据使用各国家统计机构（SENASICA/SENACSA/APEDA/MAFF/KREI/DAFF），区别于 COMTRADE 年度数据

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 启动 `pnpm dev` 访问 `/market-analysis/cattle-global`，逐一验证 6 国 tab 新增图表渲染 | 开发者 | P0 | 即时 |
| 2 | 确认 JP/KR 价格趋势图数据点合理（无空值/断点） | 开发者 | P1 | 验证后 |
| 3 | 确认 6 国贸易趋势图月聚合正确（无重复/遗漏） | 开发者 | P1 | 验证后 |

---

## ⚠️ 待完善 / 已知局限

- 预存 TS 错误：`CountryTradeSection.vue:450` — `comextExportByProductOption` 调用 `buildStackedBarChart` 时参数类型不匹配（`{name, data, unit}[]` vs `ProductionStackItem[]`），属于 EU 补全遗留问题，不在本次范围
- MX/IN/ZA 的 `state`/`province` 地理维度字段（如 `india_production.state`）未做分组可视化，留待后续
- 国内贸易表的数据量和覆盖时间范围需运行时确认

---

## 📚 数据来源 & 成员产出索引

- 后端 DDL 参考：`backend/src/apps/crawler/cattle_global/infrastructure/adapters/{japan_maff,korea_krei,mexico_senasica,paraguay_senacsa,india_apeda,south_africa_daff}.py`
- 前端类型：`src/types/cattle-global/country.ts`
- Extractor：`src/utils/cattle-global/extractors-core.ts`
- 聚合器：`src/utils/cattle-global/country-aggregator.ts`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
