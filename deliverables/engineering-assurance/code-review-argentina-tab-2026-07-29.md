# 阿根廷Tab数据质量问题 — 综合代码审查报告

**日期**：2026-07-29 **工作流**：工作流 1（全面代码审查） **参与成员**：Cody（代码审查师）、Zhen（工程督导·汇编） **探索支持**：explore-argentina-frontend、explore-argentina-backend

---

## 📌 TL;DR（执行摘要）

- 整体结论：阿根廷Tab存在6个前端展示问题，**全部为代码层面可修复**，无后端数据源问题
- 严重度分布：🔴严重 0 项 / 🟠高 4 项 / 🟡中 2 项 / 🟢低 0 项
- 阻塞/非阻塞：非阻塞（纯前端展示问题，不影响数据正确性）
- 核心根因：
  1. `monthlySummaryData` 的 `b8bCattlePriceOption` 和 `b8aIgmagOption` 直接使用 `Periodo`（年份）作 X 轴，但同数据源的 `b8MonthlySummaryOption` 已正确实现了日期重建（`i%12`）——需要对齐
  2. 11处 MAG/MAGyP 图表标题硬编码了数据源前缀，meta 中已有 source 字段
  3. FAO 饲料数据只到2014年，代码已正确跳过过滤但 UI 未标注
  4. INMAG/IGMAG 图例未翻译
  5. MAG-1a 入场图 X 轴 `climateXAxisFormatter` 对非01-01的 `YYYY-MM-DD` 会保留完整日期（功能正常，但用户期望强制 `YYYY-MM-DD` 格式）

---

## 🎯 核心结论卡片

| 项目       | 内容                                                       |
| ---------- | ---------------------------------------------------------- |
| 整体评级   | 🟡 有条件通过（数据正确但展示有瑕疵）                      |
| 阻塞项数量 | 0                                                          |
| 关键行动项 | 8 条                                                       |
| 建议下一步 | 按 P0→P1→P2 顺序修复：X轴格式 → 标题去MAG前缀 → 标签中文化 |

---

## 🔍 审查发现（按严重度排序）

| # | 严重度 | 类别 | 文件:行 | 问题描述 | 建议修复 | 来源 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 🟠高 | 数据展示 | `use-argentina-live-cattle-charts.ts:113-132,293-305` | **IGMAG / 分品类活牛价格 X 轴显示年份而非 YYYY-MM**：meta 标注"月度"但图表为年度。`monthlySummaryData` 的 `rowsToRecord` 使用 `Periodo`（年份如"2016"）作时间键，而 `buildPriceSeries(ms, 'Periodo', keys, ...)` 直接将其作为 X 轴值。对比：同数据源的 `b8MonthlySummaryOption`（ArgentinaMidstream.vue:354-358）已通过 `i%12` 重建了 `YYYY-MM` 日期——`b8bCattlePriceOption` 和 `b8aIgmagOption` 缺失此逻辑 | 在 `b8bCattlePriceOption` 和 `b8aIgmagOption` 中加入与 `b8MonthlySummaryOption` 相同的日期重建逻辑：`const month = (i % 12) + 1; const date = \`${year}-${String(month).padStart(2, '0')}\`` | Cody |
| 2 | 🟠高 | 数据展示 | `ArgentinaLiveCattleSection.vue:159,168,177,186,195,204,213,222,230,240` `ArgentinaMidstream.vue:47` | **所有 MAG/MAGyP 数据源图表标题含冗余前缀**：11处标题硬编码了"MAG"或"MAGyP"（如"MAG 入场头数 + 总交易额"、"MAGyP 月度摘要 — 牛类别价格趋势"）。meta 中已有 `source: 'MAG'` / `source: 'MAGyP'`，标题重复冗余 | 移除所有标题中的"MAG "/"MAGyP "前缀，保留 meta source 字段即可 | Cody |
| 3 | 🟠高 | 数据展示 | `ForageSection.vue:19,28` `argentina-data.ts:393-397,418-419` | **饲料原料生产者价格只显示到2013/2014年**：FAO 数据源（`cattle_fao__fao_prices` 表）只覆盖到2014年。代码在 `argentina-data.ts:418-419` 正确跳过了 forage 数据的日期过滤（注释：`FAO 饲料数据只到 2014 年`），但标题未标注截止年份，用户误以为日期过滤失效 | 在饲料图表标题或 subtext 中标注"（截至2014年）"，参考 S2 南共市牛价的 `data-stale-badge` 模式 | Cody |
| 4 | 🟠高 | 数据展示 | `ForageSection.vue:28` `argentina-data.ts:418-419` | **饲料原料 PPI 不受数据周期控制器约束**：与问题3同根因，代码故意跳过了 foragePricePpi 的日期过滤以避免全部数据被过滤。用户期望控制器能影响所有图表 | 与问题3合并处理：标注"数据截止2014年，不受周期筛选器控制" | Cody |
| 5 | 🟡中 | 数据展示 | `use-argentina-live-cattle-charts.ts:469,512,524` | **INMAG vs IGMAG 图表图例全英文**：legend data `['INMAG', 'IGMAG']`（第469行），series.name 也是英文（第512行 INMAG，第524行 IGMAG）。IGMAG = Índice General del Mercado Agropecuario（农牧市场综合指数），INMAG = Índice de Novillos del Mercado Agropecuario（农牧市场阉牛指数） | legend 和 series.name 改为 `['农牧市场阉牛指数(INMAG)', '农牧市场综合指数(IGMAG)']` | Cody |
| 6 | 🟡中 | 数据展示 | `use-argentina-live-cattle-charts.ts:381` `echarts/common.ts:climateXAxisFormatter` | **MAG-1a 入场头数 X 轴格式**：`fecha` 字段经后端 `_inject_fecha()` 标准化为 `YYYY-MM-DD`。`climateXAxisFormatter` 对非01-01的日期保留 `YYYY-MM-DD` 格式，对01-01显示为年份。功能基本正常，但用户期望**强制显示 `YYYY-MM-DD`**（而非被 formatter 自动处理）。需确认实际数据中日期的分布 | 验证数据库中 `mag_totales_cabezas.fecha` 的实际日期分布。如果大部分日期不是01-01，则 `climateXAxisFormatter` 行为正确。如需强制格式，可在 `mag1aOption` 中覆盖 xAxis.axisLabel.formatter | Cody |

---

## 🏗️ 架构影响评估

### 数据流全景

```
┌─ MAGyP 数据源 ─────────────────────────────────────────────┐
│  argentina_magyp.py → 下载 .xlsx → SQLite (cattle_argentina.db) │
│  表: magyp_monthly_summary (Periodo + period 双列)            │
│      magyp_industry_indicators, magyp_cattle_slaughter, etc.  │
├─ IPCVA 数据源 ─────────────────────────────────────────────┤
│  argentina_ipcva.py → HTTP POST → BS4 解析 → SQLite          │
│  表: ipcva_precios_pie, ipcva_precios_gancho, etc.           │
├─ MAG 数据源 ────────────────────────────────────────────────┤
│  argentina_mag.py → HTTP GET → BS4 解析 → SQLite             │
│  fecha 经 _inject_fecha() 标准化为 YYYY-MM-DD                │
│  表: mag_totales_cabezas, mag_igmag, mag_precios_categoria... │
├─ FAO 数据源 ────────────────────────────────────────────────┤
│  fao 采集器 → SQLite (cattle_fao.db)                         │
│  表: cattle_fao__fao_prices (数据只到 2014 年)               │
└──────────────────────────────────────────────────────────────┘
         │
         ▼ 前端数据层 (argentina-data.ts)
  ┌──────────────────────────────────────────────────┐
  │  rowsToRecord: Periodo → 时间键 (年份)            │
  │  foragePriceUsd/foragePricePpi: 跳过日期过滤       │
  │  其他表: filterRecordByDateRange 正常过滤          │
  └──────────────────────────────────────────────────┘
         │
         ▼ Vue 组件 + Composables
  ┌──────────────────────────────────────────────────────────┐
  │  ArgentinaMidstream.vue:                                 │
  │    b8MonthlySummaryOption ✅ 通过 i%12 重建 YYYY-MM       │
  │  use-argentina-live-cattle-charts.ts:                    │
  │    b8bCattlePriceOption ❌ 直接用 Periodo (年份)          │
  │    b8aIgmagOption ❌ 直接用 Periodo (年份)               │
  │    mag1aOption: fecha → climateXAxisFormatter             │
  └──────────────────────────────────────────────────────────┘
```

### 关键发现

1. **monthlySummaryData 的双时间列问题**：数据库表 `magyp_monthly_summary` 同时存在 `period`（YYYY-MM）和 `Periodo`（YYYY）两列。`rowsToRecord` 将 `Periodo` 设为时间键（argentina-data.ts:301），丢弃了 `period`。`b8MonthlySummaryOption`（ArgentinaMidstream.vue:354-358）通过 `i%12` 手动重建了 `YYYY-MM`，但 `b8bCattlePriceOption` 和 `b8aIgmagOption`（use-argentina-live-cattle-charts.ts）缺失此逻辑。**建议**：在 `rowsToRecord` 中保留 `period` 列，或统一使用重建逻辑

2. **ForageSection 日期过滤被正确跳过**：`argentina-data.ts:418-419` 注释明确说明原因，但 UI 无提示。参考 S2 南共市牛价的 `data-stale-badge` 模式（ArgentinaLiveCattleSection.vue:137-138）可实现相同效果

3. **MAG 标题前缀影响范围**：S2 养殖段 10 处 + S3 屠宰段 1 处（MAGyP 月度摘要），共 11 处

4. **ECharts `climateXAxisFormatter` 行为**：
   - `YYYY-MM-DD` 且 mm=01, dd=01 → 显示年份（视为年度数据）
   - `YYYY-MM-DD` 其他日期 → 保留 `YYYY-MM-DD`（日度数据）
   - `YYYY-MM` → 保留 `YYYY-MM`（月度数据）
   - `YYYY` → 保留 `YYYY`（年度数据）

   对于 MAG-1a 的日度数据，非01-01的日期会正确显示为 `YYYY-MM-DD`。用户报告可能是针对01-01的边界情况

---

## 🧪 测试覆盖评估

当前测试文件：

- `src/views/market-analysis/cattle-global/__tests__/dashboard-loaders.test.ts`
- `src/views/market-analysis/cattle-global/__tests__/country-aggregator.test.ts`
- `src/utils/cattle-global/__tests__/fetcher.test.ts`
- `src/utils/cattle-global/__tests__/extractors-core.test.ts`

**缺失的测试**：

- ❌ 无 `monthlySummaryData` 的 `Periodo` → `YYYY-MM` 日期重建逻辑测试
- ❌ 无 MAG 图表标题的回归测试（快照/集成）
- ❌ 无 INMAG/IGMAG 标签翻译的单元测试
- ❌ 无 `fecha` 格式标准化测试
- ❌ 无 `climateXAxisFormatter` 对日度 `YYYY-MM-DD` 的处理测试

---

## ✅ 行动清单（按优先级排序）

| # | 行动 | 负责角色 | 紧急度 | 文件 | 预期完成 |
| --- | --- | --- | --- | --- | --- |
| 1 | **修复 IGMAG/分品类活牛价格 X 轴**：在 `b8bCattlePriceOption` 和 `b8aIgmagOption` 中加入 `i%12` 日期重建逻辑，对齐 `b8MonthlySummaryOption` 的实现 | 前端开发 | P0 | `use-argentina-live-cattle-charts.ts` L113-132, L293-305 | 立即 |
| 2 | **移除 MAG/MAGyP 标题前缀**（11处）：`ArgentinaLiveCattleSection.vue` 10处 + `ArgentinaMidstream.vue` 1处 | 前端开发 | P0 | 见行动清单附录 | 立即 |
| 3 | **INMAG/IGMAG 图例中文化**：legend data 和 series.name 改为中文 | 前端开发 | P1 | `use-argentina-live-cattle-charts.ts` L469, L512, L524 | 本周 |
| 4 | **饲料图表标注数据截止年份**："（截至2014年）"badge，参考南共市牛价 `data-stale-badge` 模式 | 前端开发 | P1 | `ForageSection.vue` L19, L28 | 本周 |
| 5 | **验证 MAG-1a X 轴格式**：检查 `mag_totales_cabezas.fecha` 日期分布，确认 `climateXAxisFormatter` 行为是否符合预期 | 前端开发 | P1 | `use-argentina-live-cattle-charts.ts` L381 | 本周 |
| 6 | 添加 `monthlySummaryData` 日期重建逻辑的单元测试 | 测试 | P2 | 新建测试文件 | 下迭代 |
| 7 | 添加 MAG 图表标题的回归测试 | 测试 | P2 | 新建/扩展现有测试 | 下迭代 |
| 8 | 在 `rowsToRecord` 中保留 `period` 列（避免依赖 `i%12` 重建） | 后端/前端 | P2 | `argentina-data.ts` L301 | 下迭代 |

### 行动清单附录：需要修改标题的 11 处位置

**ArgentinaLiveCattleSection.vue（S2 养殖段，10处）**：| 行号 | 原标题 | 修改后 | |------|--------|--------| | 159 | `"MAG 入场头数 + 总交易额"` | `"入场头数 + 总交易额"` | | 168 | `"MAG INMAG vs IGMAG 指数"` | `"INMAG vs IGMAG 指数"` | | 177 | `"MAG 6大品类均价 (ARS/kg)"` | `"6大品类均价 (ARS/kg)"` | | 186 | `"MAG 牛只日度流动"` | `"牛只日度流动"` | | 195 | `"MAG 省份入场分布"` | `"省份入场分布"` | | 204 | `"MAG RUCA 各品类日均价"` | `"RUCA 各品类日均价"` | | 213 | `"MAG 逐笔加权均价（按 kgs 加权）"` | `"逐笔加权均价（按 kgs 加权）"` | | 222 | `"MAG 逐笔日成交量（按品类）"` | `"逐笔日成交量（按品类）"` | | 230 | `"MAG 牧场租赁指数"` | `"牧场租赁指数"` | | 240 | `"MAG 小阉牛 401-420kg 日均价"` | `"小阉牛 401-420kg 日均价"` |

**ArgentinaMidstream.vue（S3 屠宰段，1处）**：| 行号 | 原标题 | 修改后 | |------|--------|--------| | 47 | `"MAGyP 月度摘要 — 牛类别价格趋势"` | `"月度摘要 — 牛类别价格趋势"` |

---

## ⚠️ 待完善 / 已知局限

- **FAO 饲料数据历史限制**：阿根廷 FAO 饲料原料数据仅覆盖到 2014 年左右（数据源：`cattle_fao__fao_prices` 表），这是 FAO 数据源本身的限制，无法通过代码修复。建议在 UI 上明确标注，参考南共市牛价对比的 `data-stale-badge` 标记模式
- **MAG 数据源活跃性**：MAG 网站（mercadoagroganadero.com.ar）数据每日更新中，日度数据正常；南共市/国际牛价对比数据已停更（截至2025-12，已在 UI 标注 `data-stale-badge`）
- **monthlySummaryData 表设计**：同时存在 `period`（YYYY-MM）和 `Periodo`（YYYY）两列（大小写不同），`rowsToRecord` 丢弃了 `period`。建议在数据处理层保留 `period` 列，避免依赖 `i%12` 重建
- **MAGyP mercosur_price / international_price**：两个表已停更至 2025-12（前端已标记），采集器仍会尝试获取但不会更新

---

## 📚 数据来源 & 成员产出索引

- **Cody（代码审查师）**：基于代码静态分析，审查了6个问题的根因和修复方案
- **explore-argentina-frontend**：完整探索了30个前端文件，含5个Vue组件、4个数据/工具层、1个Composable、5个配置文件、4个Store/API/类型文件、6个ECharts子模块
- **explore-argentina-backend**：完整探索了后端采集器（ArgentinaCollector + 3个适配器）、API路由层、数据清洗规则、数据仓储层、市场洞察数据层
- **代码探索覆盖文件**（前端）：
  - `src/views/market-analysis/cattle-global/components/argentina/ArgentinaLiveCattleSection.vue`（317行）
  - `src/views/market-analysis/cattle-global/components/argentina/ArgentinaMidstream.vue`（497行）
  - `src/views/market-analysis/cattle-global/components/argentina/ArgentinaBeefPriceSection.vue`（210行）
  - `src/views/market-analysis/cattle-global/components/argentina/ArgentinaTradeSection.vue`（145行）
  - `src/views/market-analysis/cattle-global/composables/use-argentina-live-cattle-charts.ts`（895行）
  - `src/utils/cattle-global/argentina-data.ts`（669行）
  - `src/utils/cattle-global/argentina-labels.ts`（238行）
  - `src/utils/cattle-global/date-filter.ts`（91行）
  - `src/utils/cattle-global/echarts/common.ts`（climateXAxisFormatter）
  - `src/utils/cattle-global/echarts/dual-axis.ts`（buildDualAxisLineChart）
  - `src/views/market-analysis/cattle-global/components/forage/ForageSection.vue`（229行）
  - `src/views/market-analysis/cattle-global/components/dashboard/chain-sections.ts`
- **代码探索覆盖文件**（后端）：
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_mag.py`（\_inject_fecha, \_normalize_date）
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_magyp.py`
  - `backend/src/apps/crawler/cattle_global/infrastructure/adapters/argentina_ipcva.py`
  - `backend/src/apps/crawler/cattle_global/infrastructure/collectors/argentina_collector.py`
  - `backend/src/apps/crawler/cattle_global/infrastructure/shared/data_cleaner.py`

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
