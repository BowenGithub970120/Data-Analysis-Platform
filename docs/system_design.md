# 全站 dataZoom 现状排查 + "数据周期 → x 轴窗口" 统一机制设计

> 作者：Bob（Architect）范围：`cattle-global` 全部 18 个 tab（**排除** `TAB_KEYS.GLOBAL` 全球供需平衡表）目标：确认所有图表 dataZoom 现状；设计"数据周期 → dataZoom start/end 百分比"统一机制；输出有序任务清单

---

## Part A: 现状排查（A 部分）

### A.1 数据流现状（为什么"数据周期"当前是过滤语义）

```
用户选择周期 (displayDateStart/displayDateEnd, YYYY-MM-DD)
        │  index.vue watch
        ▼
store.loadTabData(tab, {force:true})
        │  dashboard-loaders.ts 注册的 loader
        ▼
aggregator 把周期作为【数据过滤参数】传给后端：
  ├─ fetchCountryTables(countryId, {start,end})        → 后端 SQL date 过滤（country-aggregator.ts:162-166）
  ├─ filterByDateRange(data, start, end)                → 客户端二次裁剪（country-aggregator.ts 大量调用）
  ├─ getErsFeedGrains({start_year, end_year})           → year >= ? AND year <= ?（usa-extended-aggregator.ts:153-156）
  ├─ getErsLivestockOutlook({start_year, end_year})     → 同上（:157-160）
  ├─ getNassCattleInventory({start_year, end_year})     → 同上（:161-164）
  └─ getCftcCot/getNassCropProgress/getBoxedBeefCutout/...（{start,end} 参数）
        │
        ▼
图表拿到的是【已被周期过滤后的数据】+ 条件性 dataZoom（isMultiYear>24 才加，默认最近10年）
```

**结论**：当前"数据周期"是**数据过滤**语义，与用户要求的"**数据全量 + dataZoom 轴窗口**"语义不符。用户点名的 `ErsFeedGrainsSection` 正是该模式的代表。

### A.2 关键工具函数现状（已核实）

| 位置 | 现状 |
| --- | --- |
| `src/utils/cattle-global/echarts/common.ts:138` `createDataZoom(dates)` | 硬编码"最近10年"窗口（maxDate-10年→startPercent），返回 `[{slider},{inside}]`；空数组/解析失败回退 0-100。**不接收周期参数** |
| `src/utils/cattle-global/echarts/line.ts:107` `buildMultiLineChart(series, title?, meta?)` | `isMultiYear = allDates.length > 24` 时才 `dataZoom: createDataZoom(allDates)`（:114,:224）。**不接收周期参数** |
| `src/utils/cattle-global/echarts/bar.ts` / `dual-axis.ts` / `candlestick.ts` | 同样 `isMultiYear>24` 条件 + `createDataZoom` 默认10年 |
| `src/views/market-analysis/cattle-global/composables/use-futures-charts.ts:32-34,254-255,273-281` | **昨天新增** `dateRange?: Ref` 可选参数 + `getTableData(..., dr)` 过滤 + watch 重拉 → **需回退** |
| `src/views/market-analysis/cattle-global/components/us/FuturesSection.vue:98-116` | 从 store 构造 dateRange 传入 `useFuturesCharts(dateRange)` → **需回退** |

### A.3 后端确认：`/ers-feed-grains/` 确实按年份过滤

- 路由：`backend/src/apps/crawler/cattle_global/api/ers_feed_grains.py:27-48`
- Handler：`backend/src/apps/crawler/cattle_global/application/handlers/ers_feed_grains_handler.py:88-93`

```sql
if query.start_year is not None:  where_clauses.append("year >= ?")
if query.end_year   is not None:  where_clauses.append("year <= ?")
```

**确认：前端传 `start_year/end_year` 时，后端 SQL 真的过滤** → `ErsFeedGrainsSection` 数据不是全量。

### A.4 全站排查清单

> 图例：✅=已达标/保持现状；🔧=需接入新机制（待改）；⛔=硬约束排除/不改；🔶=数据全量但 dataZoom 为 builder 条件默认10年（参照形态，本次不改，可后续统一）

#### 美国 Tab（USADashboard）

| # | 组件 | 文件:行号 | x轴类型 | 现有 dataZoom | 数据是否全量 | 是否需接入 |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | 饲料谷物年度用量（按品种）ErsFeedGrainsSection | `sections/us/ErsFeedGrainsSection.vue:76-77,132,193` | 年度(category) | 条件启用 `createDataZoom(years)` 默认10年（>24年才加） | ❌ 被 `start_year/end_year` 过滤（aggregator:153-156，后端确认） | 🔧 **必改（用户点名）** |
| 2 | ERS 活畜展望 ErsLivestockOutlookSection | `sections/us/ErsLivestockOutlookSection.vue:135-136,180` | 年度(category) | 条件启用 `createDataZoom(yearLabels)` 默认10年 | ❌ 被 `start_year/end_year` 过滤（aggregator:157-160） | 🔧 同类（同 aggregator 一处改） |
| 3 | NASS 牛存栏 NassInventorySection | `sections/us/NassInventorySection.vue:242,337` | 年度(category) | 条件启用 `createDataZoom(years/yearLabels)` | ❌ 被 `start_year/end_year` 过滤（aggregator:161-164） | 🔧 同类（同 aggregator 一处改） |
| 4 | NASS 育肥牛 NassCattleOnFeedSection | `sections/us/NassCattleOnFeedSection.vue:111` | 年度(category) | 条件启用 `createDataZoom(years)` | ❓ 来自 `extended.nassCattleOnFeed`（fetchCountryTables dateRange 过滤，无 date 列时后端忽略→可能全量，需确认） | 🔧 若全量：仅 dataZoom 跟随周期；若过滤：同 #1 处理 |
| 5 | 期货 K 线 + 价差 FuturesSection | `components/us/FuturesSection.vue:98-116`；`composables/use-futures-charts.ts:32-34,254-255,273-281,160,245` | 日度(category) | ✅ `createDataZoom(allDates)` 固定10年 | ❌ 昨天被改成 `getTableData(..., dateRange)` 过滤 | ⛔ **回退**（恢复全量 + 固定10年，见 B.5） |
| 6 | 玉米 WASDE CornWasdeSection | `sections/us/CornWasdeSection.vue:72-79`；`composables/use-wasde-data.ts:51,123-128,158-160` | 年度 | ✅ 有（builder/条件） | ❌ 被过滤（getWasdeData start_date/end_date） | ⛔ 硬约束保持数据过滤不动 |
| 7 | 直接屠宰 DirectSlaughterSection | `sections/us/DirectSlaughterSection.vue:127-130,158` | 日度 | ✅ 条件 `createDataZoom`（:255,320,394） | ❌ 被过滤（getDirectSlaughter start/end） | ⛔ 硬约束保持不动 |
| 8 | 每日摘要 DailySummarySection | `sections/us/DailySummarySection.vue:186-189,240` | 日度 | ✅ 条件 `createDataZoom`（:443,528） | ❌ 被过滤（getDailySummary start/end） | ⛔ 硬约束保持不动 |
| 9 | USDA 周度肉类产量 USDAWeeklyMeatProductionChart | `sections/us/USDAWeeklyMeatProductionChart.vue:78-83,98` | 周度 | ✅ 条件 `createDataZoom`（:177） | ❌ 被过滤（getTableData dateRange） | ⛔ 硬约束保持不动 |
| 10 | AMS 价格 AmsPriceSection | `sections/us/AmsPriceSection.vue:149` | 日度 | ✅ 条件 `createDataZoom(allDates)` | ❌ 被过滤（aggregator amsParams） | 🔶 未点名，aggregator 层过滤，本次不改（列入待明确） |
| 11 | 盒装牛肉切割 BoxedBeefCutoutSection | `sections/us/BoxedBeefCutoutSection.vue:238` | 日度 | ✅ 条件 `createDataZoom(allDates)` | ❌ 被过滤（getBoxedBeefCutout start/end） | 🔶 同上 |
| 12 | CFTC COT CftcCotSection | `sections/us/CftcCotSection.vue:262,356,424,479` | 周度 | ✅ 条件 `createDataZoom(dates)` | ❌ 被过滤（getCftcCot start/end） | 🔶 同上 |
| 13 | 冷库库存 ColdStorageSection | `sections/us/ColdStorageSection.vue:201` | 月度 | ✅ 条件 `createDataZoom(allDates)` | ❌ 被过滤（getColdStorage start/end 年份） | 🔶 同上 |
| 14 | 干旱监测 DroughtMonitorChart | `sections/us/DroughtMonitorChart.vue:169` | 周度 | ✅ 条件 `createDataZoom(dates)` | ❌ 被过滤（getDroughtMonitor start/end） | 🔶 同上 |
| 15 | 州 PDSI UsaPdsiSection | `sections/us/UsaPdsiSection.vue:264` | 月度 | ✅ 条件 `createDataZoom(dates)` | ❌ 被过滤（country-aggregator:397） | 🔶 同上 |
| 16 | Steer 价格 SteerPriceChart | `sections/us/SteerPriceChart.vue:156` | 日度 | ✅ 条件 `createDataZoom(allDates)` | ❌ 被过滤（getFeedlotCost start/end） | 🔶 同上 |
| 17 | USDA 存栏 UsdaInventorySection | `sections/us/UsdaInventorySection.vue:170,269` | 年度/日度 | ✅ 条件 `createDataZoom` | ❓ 来自 country-aggregator overview/midstream（过滤） | 🔶 同上 |
| 18 | USDA 屠宰 UsdaSlaughterSection | `sections/us/UsdaSlaughterSection.vue:182,275,316` | 年度/月度 | ✅ 条件 `createDataZoom` | ❓ 来自 overview/extended（过滤） | 🔶 同上 |
| 19 | 周度屠宰 WeeklySlaughterChart | `sections/us/WeeklySlaughterChart.vue:111,177` | 周度 | ✅ 条件 `createDataZoom` | ❌ 被过滤（getWeeklySlaughter start/end） | 🔶 同上 |
| 20 | NASS 作物进度 NassCropProgressSection | `composables/use-nass-crop-data.ts:244,344` | 周度 | ✅ `createDataZoom(weeks/dates)` | ❌ 被过滤（年份参数） | 🔶 同上 |
| 21 | 饲料价格（FAO）ForageSection | `components/forage/ForageSection.vue:197-216` | 年度 | ✅ builder 条件 `createDataZoom` 默认10年 | ✅ **全量**（country-aggregator:387-395 非 Europe 不过滤） | ✅ **参照形态，不动** |
| 22 | 育肥成本 FeedlotCostChart | `sections/us/FeedlotCostChart.vue` | 日度 | ✅ 条件 | ❓ 占位/过滤 | 🔶 未点名，本次不改 |

#### 巴西 Tab（BrazilDashboard）

| # | 组件 | 文件:行号 | x轴类型 | 现有 dataZoom | 数据是否全量 | 是否需接入 |
| --- | --- | --- | --- | --- | --- | --- |
| 23 | FAO 牛肉价格 BrazilBeefPriceSection | `components/brazil/BrazilBeefPriceSection.vue:77,83,94` | 年度 | ✅ builder 条件 `createDataZoom` | ✅ FAO 年度全量 | ✅ 参照形态 |
| 24 | 活牛价格（多指标） | `components/brazil/BrazilLiveCattleSection.vue:504` | 日度/月 | ✅ builder 条件 | ❓ 过滤 | 🔶 未点名，本次不改 |
| 25 | B3 期货 K 线（连续/单合约） | `components/brazil/BrazilLiveCattleSection.vue:521,534` | 日度 | ✅ builder 条件 `createDataZoom` | ✅ 全量 | ✅ 保持 |
| 26 | **B3 牛肉企业股价 K 线** | `components/brazil/BrazilLiveCattleSection.vue:154,196-238` | 日度 | ✅ 显式 dataZoom（:238） | ✅ **自取全量**（getTableData 50000 无 dateRange） | ⛔ **硬约束不修** |
| 27 | 巴西中游图表 | `composables/use-brazil-midstream-charts.ts:449,534` | 月/日 | ✅ 显式/条件 dataZoom | ❓ 过滤 | 🔶 未点名，本次不改 |
| 28 | 巴西贸易 BrazilTradeSection | `components/brazil/BrazilTradeSection.vue:484,611`（另 builder 条件） | 年/月 | ✅ 显式/条件 | ❓ 过滤 | 🔶 未点名，本次不改 |

#### 阿根廷 Tab（ArgentinaDashboard）

| # | 组件 | 文件:行号 | x轴类型 | 现有 dataZoom | 数据是否全量 | 是否需接入 |
| --- | --- | --- | --- | --- | --- | --- |
| 29 | 牛肉价格 ArgentinaBeefPriceSection | `components/argentina/ArgentinaBeefPriceSection.vue:169-324` | 年/月/日 | ✅ builder 条件 | ❓ 混合（FAO 全量 / INDEC 过滤） | 🔶 未点名，本次不改 |
| 30 | 中游 ArgentinaMidstream | `components/argentina/ArgentinaMidstream.vue:213-530` | 月/日 | ✅ builder 条件 | ❓ 过滤 | 🔶 未点名，本次不改 |
| 31 | 贸易 ArgentinaTradeSection | `components/argentina/ArgentinaTradeSection.vue:98-204` | 年/月 | ✅ builder 条件 | ❓ 过滤 | 🔶 未点名，本次不改 |
| 32 | 活牛图表 | `composables/use-argentina-live-cattle-charts.ts:560,1052` | 日度 | ✅ 显式/条件 dataZoom | ❓ 过滤 | 🔶 未点名，本次不改 |

#### 澳大利亚 Tab（AustraliaDashboard）

| # | 组件 | 文件:行号 | x轴类型 | 现有 dataZoom | 数据是否全量 | 是否需接入 |
| --- | --- | --- | --- | --- | --- | --- |
| 33 | Australia\* 系列（价格/出口/屠宰/存栏/拍卖） | `components/australia/*.vue`（如 AustraliaExportComposite.vue:161,196,214,224；AustraliaYardingsSection.vue:243 等） | 年/月/周 | ✅ builder 条件 `createDataZoom` | ❓ 混合（MLA 部分全量） | 🔶 未点名，本次不改 |
| 34 | 出口/价格 Composite | `components/australia/AustraliaBeefPriceComposite.vue:119,138` 等 | 年度 | ✅ builder 条件 | ✅ FAO/MLA 年度全量 | ✅ 参照形态 |

#### 通用国家 Tab（URU/CAN/NZL/EUR/MEX/PAR/JPN/KOR/ZAF，CountryDashboard）

| # | 组件 | 文件:行号 | x轴类型 | 现有 dataZoom | 数据是否全量 | 是否需接入 |
| --- | --- | --- | --- | --- | --- | --- |
| 35 | 上游/中游/下游/贸易（CountryMidstream/Trade/Downstream） | `components/sections/CountryMidstreamSection.vue:102,143,194,278`；`components/sections/CountryTradeSection.vue`；`composables/use-country-downstream-charts.ts:86-417` | 年/月/日 | ✅ builder 条件 `createDataZoom` | ❌ aggregator 过滤（fetchCountryTables dateRange） | 🔶 未点名，本次不改 |
| 36 | 屠宰/产量/存栏 composables | `composables/use-slaughter-charts.ts:248,261-452`；`use-production-charts.ts:74-341`；`use-inventory-charts.ts:35-158`；`use-uk-charts.ts:30-137`；`use-usda-psd-charts.ts:70,136` | 年/月/周/日 | ✅ builder 条件 `createDataZoom` | ❌ aggregator 过滤 | 🔶 未点名，本次不改 |

#### 气候 Tab（ClimateDashboard）+ 牧区 Tab（PastureDashboard）

| # | 组件 | 文件:行号 | x轴类型 | 现有 dataZoom | 数据是否全量 | 是否需接入 |
| --- | --- | --- | --- | --- | --- | --- |
| 37 | 气候 Decadal/Overview/Monitor/Teleconnection/Tropical/Analog | `components/climate/DecadalSection.vue:122-131`；`MonitorSection.vue:60,68` 等 | 月/日 | ✅ builder 条件 | ❓ aggregator 过滤（climate-aggregator） | 🔶 未点名，本次不改 |
| 38 | 气候期货 K 线 GrainFuturesSection | `components/climate/GrainFuturesSection.vue:55` | 日度 | ✅ builder 条件 `createDataZoom` | ✅ 全量 | ✅ 保持 |
| 39 | MJO 相位图 MjoPhaseDiagram | `composables/use-mjo-phase-data.ts` | 非时间轴（相位空间） | N/A | N/A | ✅ 不适用 |
| 40 | 牧区 Pasture\*（干旱/NASS/NDVI/PDSI/天气） | `sections/pasture/PastureDroughtSection.vue:302`；`PastureNassSection.vue:176`；`PastureNdviSection.vue:225`；`PasturePdsiSection.vue:232`；`PastureWeather125Section.vue:215`；`PastureWeatherSection.vue:296`；`composables/use-pasture-health.ts:140,189` | 日/月 | ✅ 显式 dataZoom（slider+inside，**start/end 缺省=全窗0-100**） | ❌ aggregator 过滤 | 🔶 未点名，本次不改（dataZoom 全窗 = 显示过滤后全部，与周期语义自洽） |

#### 海运 Tab（ShippingDashboard）

| # | 组件 | 文件:行号 | x轴类型 | 现有 dataZoom | 数据是否全量 | 是否需接入 |
| --- | --- | --- | --- | --- | --- | --- |
| 41 | 运价趋势 TrendChart | `components/shipping/TrendChart.vue:136` | 日度 | ✅ 显式 dataZoom | ❌ getShippingSectionData(start,end) 过滤 | 🔶 未点名，本次不改 |
| 42 | SCFIS K 线 ScfisCandlestickChart | `components/shipping/ScfisCandlestickChart.vue:31-142` | 日度 | ✅ buildB3ContinuousChart 条件 dataZoom | ❓ 过滤 | 🔶 未点名，本次不改 |

#### 全球供需平衡表 Tab（GLOBAL）

| # | 组件 | 文件:行号 | 说明 |
| --- | --- | --- | --- |
| — | GlobalDashboard / components/global/_ / sections/global/_ | 全部 | ⛔ **完全排除（硬约束）** |

### A.5 待改图清单（汇总）

| 优先级 | 图表 | 文件:行号 | 问题 | 修法 |
| --- | --- | --- | --- | --- |
| P0 | 饲料谷物年度用量（按品种） | `sections/us/ErsFeedGrainsSection.vue:76-77,132,193` + `usa-extended-aggregator.ts:153-156` | 数据被年份过滤 + dataZoom 条件启用不跟随周期 | 全量拉取 + dataZoom 始终启用并跟随周期（见 B.4） |
| P0 | 期货 K 线 + 价差（回退） | `components/us/FuturesSection.vue:98-116` + `composables/use-futures-charts.ts:32-34,254-255,273-281` | 昨天改的 dateRange 过滤需回退 | 恢复全量 + `createDataZoom(allDates)` 固定10年（见 B.5） |
| P1 | ERS 活畜展望 | `sections/us/ErsLivestockOutlookSection.vue:135-136,180` + `usa-extended-aggregator.ts:157-160` | 同 #1（同 aggregator 一处改） | 同 #1 |
| P1 | NASS 牛存栏 | `sections/us/NassInventorySection.vue:242,337` + `usa-extended-aggregator.ts:161-164` | 同 #1 | 同 #1 |
| P1 | NASS 育肥牛 | `sections/us/NassCattleOnFeedSection.vue:111` | dataZoom 条件启用不跟随周期 | dataZoom 始终启用并跟随周期（数据源待确认） |

---

## Part B: 机制设计（B 部分）

### B.1 核心纯函数：`computePeriodZoomPercent(dates, range)`

**位置**：`src/utils/cattle-global/echarts/common.ts`（与 createDataZoom 同文件，纯函数、可单测）

```ts
/** 数据周期范围（YYYY-MM-DD，来自 store） */
export interface PeriodRange {
  start: string
  end: string
}

/**
 * 计算"数据周期 → dataZoom start/end 百分比"。
 * 语义：给定 x 轴时间数组（日期/年/月/季度字符串，升序）+ 周期 {start,end}，
 * 找出周期窗口内第一个/最后一个时间点在数组中的索引 → 换算百分比。
 *
 * - 数据假设已按时间升序（现有调用均满足：years.sort() / allDates.sort()）
 * - 用 parseDateValue 解析（兼容 'YYYY'/'YYYY-MM'/'YYYY-QN'/'YYYY-MM-DD'）
 * - 周期窗口与数据无交集时（周期完全在数据范围外）→ 回退到默认最近10年（与 createDataZoom 现状一致）
 * - range 为空/未传 → { start: 0, end: 100 }（全窗，由调用方决定是否回退默认）
 */
export function computePeriodZoomPercent(
  dates: string[],
  range?: PeriodRange | null
): { start: number; end: number } {
  const parsed = dates.map((d) => parseDateValue(d)?.getTime() ?? NaN).filter((t) => !isNaN(t))
  if (parsed.length === 0) return { start: 0, end: 100 }
  if (!range) return { start: 0, end: 100 }

  const startTs = parseDateValue(range.start)?.getTime()
  const endTs = parseDateValue(range.end)?.getTime()
  if (startTs == null || endTs == null) return { start: 0, end: 100 }

  // 窗口内第一个 >= startTs 的索引
  let startIdx = 0
  for (let i = 0; i < parsed.length; i++) {
    if (parsed[i] >= startTs) {
      startIdx = i
      break
    }
  }
  // 窗口内最后一个 <= endTs 的索引
  let endIdx = parsed.length - 1
  for (let i = parsed.length - 1; i >= 0; i--) {
    if (parsed[i] <= endTs) {
      endIdx = i
      break
    }
  }
  // 无交集：周期完全在数据范围外 → 回退默认（调用方 createDataZoom 会再算默认10年）
  if (endIdx < startIdx) return { start: 0, end: 100, __fallback: true } as any

  const denom = parsed.length - 1
  const startPercent = denom > 0 ? Math.round((startIdx / denom) * 100) : 0
  const endPercent = denom > 0 ? Math.round((endIdx / denom) * 100) : 100
  return {
    start: Math.max(0, Math.min(startPercent, 100)),
    end: Math.max(endPercent, startPercent) // end 至少 = start
  }
}
```

> 说明：回退标记 `__fallback` 仅为内部提示，公共返回类型保持 `{start,end}`；`createDataZoom` 内部检测到无交集时直接走默认10年分支，不暴露该字段（见 B.2 实现）。

### B.2 `createDataZoom(dates, range?)` 扩展（向后兼容）

```ts
/** 创建 dataZoom 配置。
 *  @param range 可选数据周期（YYYY-MM-DD）。传入时窗口=周期范围；
 *               不传/无交集 → 保持现状（最近10年）。现有调用不传参行为不变。
 */
export function createDataZoom(
  dates: string[],
  range?: PeriodRange | null
): Array<Record<string, unknown>> {
  // ... 现有空数组守卫（dates.length===0 / 解析失败 → 0-100 全窗）保持不变 ...

  // 周期有效且有交集 → 窗口 = 周期
  const pct = computePeriodZoomPercent(dates, range)
  if (range && pct.start > 0 && pct.end < 100) {
    return [
      { type: 'slider', start: pct.start, end: pct.end, bottom: 30, height: 16 },
      { type: 'inside', start: pct.start, end: pct.end }
    ]
  }
  // 无 range 或窗口=全窗/无交集 → 保持现状（最近10年默认）
  return defaultTenYearZoom(dates) // 现有逻辑原样抽取
}
```

**向后兼容**：所有现有 `createDataZoom(dates)` 调用不传第二个参数 → 行为与今天完全一致（最近10年）。新调用 `createDataZoom(dates, periodRange)` → 窗口跟随周期。

### B.3 共享 builder 支持可选 `periodRange`（统一机制入口）

对 `src/utils/cattle-global/echarts/line.ts` / `bar.ts` / `dual-axis.ts` 的核心 builder 增加**可选尾参**（向后兼容，现有调用不传则行为不变）：

```ts
export function buildMultiLineChart(
  series: PriceSeries[],
  title?: string,
  meta?: ChartMeta,
  periodRange?: PeriodRange | null // 新增
): EChartsCoreOption {
  // ...
  // 有 periodRange → dataZoom 始终启用，窗口=周期（不再受 isMultiYear>24 限制）
  // 无 periodRange → 保持现状（isMultiYear>24 才加，默认最近10年）
  const zoom = periodRange
    ? createDataZoom(allDates, periodRange)
    : isMultiYear
      ? createDataZoom(allDates)
      : undefined
  // grid 在 zoom 存在时用 ZOOM_GRID
}
```

涉及 builder（建议统一加）：`buildAreaChart` / `buildMultiLineChart` / `buildDualLineChart` / `buildStackedLineChart` / `buildCumulativeLineChart` / `buildSimpleLineChart`（line.ts）、`buildStackedBarChart` / `buildGroupedBarChart`（bar.ts）、`buildDualAxisChart` / `buildDualAxisLineChart` / `buildDualAxisMultiLineChart`（dual-axis.ts）。K 线 builder（candlestick.ts）不改（硬约束）。

### B.4 组件如何拿到周期 → 共享 composable `usePeriodZoom`

**新文件**：`src/views/market-analysis/cattle-global/composables/use-period-zoom.ts`

```ts
import { computed } from 'vue'
import { useCattleGlobalStore } from '@/store/modules/cattle-global'
import type { PeriodRange } from '@/utils/cattle-global/echarts/common'

/** 统一读取"数据周期"（displayDateStart/displayDateEnd）→ PeriodRange
 *  周期有默认值、不会为空；此处仍做 null 防御（返回 null 时调用方走默认10年） */
export function usePeriodZoom() {
  const store = useCattleGlobalStore()
  const periodRange = computed<PeriodRange | null>(() => {
    if (store.displayDateStart && store.displayDateEnd) {
      return { start: store.displayDateStart, end: store.displayDateEnd }
    }
    return null
  })
  return { periodRange }
}
```

**接入方式（两种，按组件形态选）**：

1. 手写 option 的组件（如 ErsFeedGrainsSection）：`const { periodRange } = usePeriodZoom()` → `createDataZoom(years, periodRange.value)`。
2. 用共享 builder 的组件：`buildMultiLineChart(series, title, meta, periodRange.value)`。

### B.5 ErsFeedGrainsSection 修法（明确方案）

1. **后端确认**：`/ers-feed-grains/` 确实按 `start_year/end_year` 过滤（A.3 已确认）→ 数据不是全量。
2. **按用户语义（数据全量 + 轴控）**：去掉年份参数 → 全量拉取。
   - `src/utils/cattle-global/usa-extended-aggregator.ts:153-156`：
     ```ts
     // 改前
     getErsFeedGrains({
       start_year: dateStart ? parseInt(dateStart.slice(0, 4)) : undefined,
       end_year: dateEnd ? parseInt(dateEnd.slice(0, 4)) : undefined
     })
     // 改后（全量）
     getErsFeedGrains()
     ```
   - 同理 `:157-160`（ErsLivestockOutlook）、`:161-164`（NassCattleInventory）→ 全量。
   - 影响面：ERS 年度数据约 60+ 行×6 品种，全量体积可忽略。
3. **组件侧**：`ErsFeedGrainsSection.vue` 引入 `usePeriodZoom()`，两处 option（:132 / :193）改为：
   ```ts
   dataZoom: createDataZoom(years.map(String), periodRange.value)
   ```
   **dataZoom 始终启用**（去掉 `isMultiYear` 门槛——因为数据全量后 isMultiYear 恒真，但语义上应明确：dataZoom 存在即用 `ZOOM_GRID`，否则普通 grid）。grid 判断改为 `dataZoom` 是否存在。
4. **效果**：默认周期=最近5年 → 全量 60 年数据 + dataZoom 窗口=最近5年；用户可拖拽查看历史；切换周期 → computed 依赖 store 自动重算窗口。

### B.6 Futures 回退方案（硬约束 1）

**目标**：恢复"全量拉取 + `createDataZoom(allDates)` 固定10年"，删除昨天的 dateRange 过滤。

1. `composables/use-futures-charts.ts`：
   - 签名恢复：`useFuturesCharts()`（删除 `dateRange?: Ref<...>` 参数，:32-34）
   - `fetchFuturesData()`：删除 `const dr = dateRange?.value ?? undefined`（:254），`getTableData('grain_futures','grain_futures',1,50000)`（dateRange 参数恢复为 undefined/删除）
   - 删除 watch 块（:273-281）
   - `klineOption` / `spreadOption` 的 `dataZoom: createDataZoom(allDates)` / `createDataZoom(spreadDates.value)` **保持不变**（固定10年）
   - 清理 `watch` / `Ref` 未使用 import
2. `components/us/FuturesSection.vue`：
   - 删除 `useCattleGlobalStore` import + `dateRange` computed（:92,98-104）
   - `useFuturesCharts()`（:116）
3. **测试同步** `src/views/market-analysis/cattle-global/__tests__/us-date-range-control.test.ts`：
   - **删除** Section 3（`useFuturesCharts — dateRange 参数`，:318-395，4 个用例）
   - **替换**为最小回归用例：`useFuturesCharts()` 调用 `getTableData` 时第 6 参为 `undefined`（全量）；不监听 store 变化重拉
   - **修改** Section 1 的 describe 文案：`computeDisplayDateRange（CornWasdeSection / FuturesSection 模式）` → 去掉 FuturesSection（仅 CornWasdeSection），因为 Futures 不再读 dateRange
   - Section 2/4/5（WasdeData / store / 专题 tab 兼容）**保留不动**（CornWasdeSection 仍走数据过滤）

### B.7 不改清单（硬约束 2/3/4/5）

- 4 个 US 组件（CornWasde / DirectSlaughter / DailySummary / USDAWeeklyMeatProductionChart）：保持"数据过滤"机制，不接入新机制。
- B3 牛肉企业股价 K 线（BrazilLiveCattleSection.vue:154,196-238）：不修。
- 全球供需平衡表 tab（GLOBAL）：完全排除。
- 空周期：store 有默认值不会为空，不处理空场景（composable 仍防御性返回 null）。

---

## Part C: 任务清单（B 部分 · 有序 · ≤5）

### C.1 Required Packages

无新增第三方依赖。全部为现有依赖：`echarts`、`pinia`、`vue`、`vitest`（测试）。

### C.2 任务列表

#### T01: 周期轴控基础设施（computePeriodZoomPercent + createDataZoom 扩展 + usePeriodZoom + 单测）

- **Source Files**:
  - `src/utils/cattle-global/echarts/common.ts`（新增 `PeriodRange` 接口、`computePeriodZoomPercent`、扩展 `createDataZoom(dates, range?)`，抽取默认10年逻辑）
  - `src/views/market-analysis/cattle-global/composables/use-period-zoom.ts`（新建 composable）
  - `src/utils/cattle-global/echarts/index.ts`（可选：re-export `PeriodRange` 类型）
  - `src/utils/cattle-global/__tests__/period-zoom.test.ts`（新建：年度/月度/日度/季度日期数组 + 周期窗口 + 无交集回退 + 向后兼容断言）
- **Dependencies**: 无（首个任务）
- **Priority**: P0
- **验收**：`createDataZoom(dates)` 不传 range 行为与现状完全一致（新增单测覆盖）；`createDataZoom(dates, range)` 正确返回周期窗口百分比；`usePeriodZoom()` 从 store 读取 `displayDateStart/displayDateEnd`；`vitest` 全部通过。

#### T02: ErsFeedGrainsSection 修复（全量拉取 + 周期轴控）

- **Source Files**:
  - `src/utils/cattle-global/usa-extended-aggregator.ts`（:153-165：`getErsFeedGrains`/`getErsLivestockOutlook`/`getNassCattleInventory` 去掉年份参数 → 全量）
  - `src/views/market-analysis/cattle-global/sections/us/ErsFeedGrainsSection.vue`（:76-77,132,193：引入 `usePeriodZoom`，`dataZoom` 始终启用并传 `periodRange`；grid 依据 dataZoom 是否存在切换 `ZOOM_GRID`）
  - `src/views/market-analysis/cattle-global/sections/us/ErsLivestockOutlookSection.vue`（:135-136,180：同上，dataZoom 始终启用 + 传 `periodRange`）
  - `src/views/market-analysis/cattle-global/sections/us/NassInventorySection.vue`（:242,337：同上）
  - `src/views/market-analysis/cattle-global/sections/us/NassCattleOnFeedSection.vue`（:111：dataZoom 始终启用 + 传 `periodRange`；数据源过滤状态待确认后决定是否同步去过滤）
- **Dependencies**: T01
- **Priority**: P0
- **验收**：页面 `/market-analysis/cattle-global`（US tab）「饲料谷物年度用量（按品种）」在默认周期（最近5年）下显示近5年窗口、可拖拽看全量历史；切换周期后窗口跟随；其余 3 图（ERS 展望 / NASS 存栏 / NASS 育肥牛）行为一致。

#### T03: Futures 回退（全量 + 固定10年）+ 测试同步

- **Source Files**:
  - `src/views/market-analysis/cattle-global/composables/use-futures-charts.ts`（:32-34,254-255,273-281：恢复签名 `useFuturesCharts()`、删除 dateRange 过滤与 watch、清理 import）
  - `src/views/market-analysis/cattle-global/components/us/FuturesSection.vue`（:92,98-104,116：删除 store/dateRange，改 `useFuturesCharts()`）
  - `src/views/market-analysis/cattle-global/__tests__/us-date-range-control.test.ts`（删除 Section 3 的 4 个 futures dateRange 用例，替换为"全量拉取 + 不重拉"回归用例；Section 1 文案去掉 FuturesSection）
- **Dependencies**: 无（与 T02 可并行，但建议在 T01 后统一跑测试）
- **Priority**: P0
- **验收**：US tab 期货 K 线/价差恢复全量数据 + dataZoom 固定最近10年；`us-date-range-control.test.ts` 通过；无残留 `dateRange` 引用。

#### T04: 共享 builder 支持 periodRange（统一机制入口，供后续图接入）

- **Source Files**:
  - `src/utils/cattle-global/echarts/line.ts`（buildAreaChart / buildMultiLineChart / buildDualLineChart / buildStackedLineChart / buildCumulativeLineChart / buildSimpleLineChart 增加可选尾参 `periodRange?`：有则 dataZoom 始终启用+跟随周期，无则保持现状）
  - `src/utils/cattle-global/echarts/bar.ts`（buildStackedBarChart / buildGroupedBarChart 同上）
  - `src/utils/cattle-global/echarts/dual-axis.ts`（buildDualAxisChart / buildDualAxisLineChart / buildDualAxisMultiLineChart 同上）
  - `src/utils/cattle-global/echarts/__tests__/echarts-builder-trade-fix.test.ts`（补充 builder 传入/不传 periodRange 的兼容断言）
  - （可选）`src/views/market-analysis/cattle-global/components/forage/ForageSection.vue` 示例接入（传 `periodRange`，验证统一入口）
- **Dependencies**: T01
- **Priority**: P1
- **验收**：现有 builder 调用（不传 periodRange）输出与改动前一致（回归测试）；传入 periodRange 的 builder 输出含跟随周期的 dataZoom。

#### T05: 回归验证

- **Source Files**:
  - `src/views/market-analysis/cattle-global/__tests__/us-date-range-control.test.ts`（最终复核）
  - `src/utils/cattle-global/__tests__/period-zoom.test.ts`（最终复核）
  - 全量 `vitest` + `vue-tsc`/`tsc` 类型检查（`package.json` 脚本）
- **Dependencies**: T01, T02, T03, T04
- **Priority**: P1
- **验收**：`npx vitest run` 全绿；`vue-tsc --noEmit`（或项目类型检查脚本）无新增错误；手工打开 `/market-analysis/cattle-global` 检查 US tab（饲料谷物/期货）、默认周期窗口、切换周期联动、拖拽缩放。

### C.3 任务依赖图

```mermaid
graph TD
  T01[T01 基础设施<br/>createDataZoom扩展+usePeriodZoom+单测]
  T02[T02 ErsFeedGrains等US年度图<br/>全量+周期轴控]
  T03[T03 Futures回退<br/>全量+固定10年+测试同步]
  T04[T04 共享builder支持periodRange]
  T05[T05 回归验证]
  T01 --> T02
  T01 --> T04
  T01 --> T03
  T02 --> T05
  T03 --> T05
  T04 --> T05
```

---

## Part D: Shared Knowledge（跨任务约定）

- 周期范围格式：`displayDateStart/displayDateEnd` 恒为 `YYYY-MM-DD`（store 默认最近5年，不会为空）。
- 数据周期语义（用户定义）：**只控制 x 轴显示窗口（dataZoom start/end），不过滤数据**；数据应全量显示。
- `createDataZoom(dates)` 不传 range = 最近10年默认（向后兼容，禁止改变现状行为）。
- `createDataZoom(dates, range)` 窗口 = 周期范围；周期与数据无交集 → 回退默认10年。
- 日期解析统一用 `parseDateValue`（common.ts，已支持 YYYY / YYYY-MM / YYYY-QN / YYYY-MM-DD / 葡萄牙语季度等），**不要**直接 `new Date('2020-Q1')`（返回 NaN）。
- x 轴时间数组传入时需升序（现有代码均满足：`years.sort()` / `allDates.sort()`）。
- 排除清单：GLOBAL tab 全量；4 个 US 组件（CornWasde/DirectSlaughter/DailySummary/USDAWeekly）数据过滤机制不动；B3 牛肉企业股价 K 线不动；K 线 builder（candlestick.ts）不加 periodRange。
- 测试：`us-date-range-control.test.ts` 的 futures 用例随 T03 同步删改。

---

## Part E: 待明确事项（Anything UNCLEAR）

1. **NassCattleOnFeedSection 数据是否全量**：数据来自 `extended.nassCattleOnFeed`（country-aggregator:431，经 `fetchCountryTables` dateRange 过滤；若底层表无 `date` 列，后端会忽略日期参数→实际全量）。需工程师实施时确认：若已全量，仅加"dataZoom 跟随周期"；若被过滤，则与 ErsFeedGrains 同法（去过滤 + 周期轴控）。
2. **A.4 中标记 🔶 的图表**（US 其余 section + 各国/气候/牧区/海运，数据均在 aggregator 层被周期过滤）：本次按硬约束 #3 不改（仅"新发现的图"）。若产品后续要求"全站统一为全量+周期轴控"，需另立专项（涉及 aggregator 层去过滤 + 所有 builder 调用传 periodRange，改动面大）。
3. **ForageSection（Europe 分支）**：`foragePriceUsd` 对 Europe 走了 `filterByDateRange`（country-aggregator:387-394），非 Europe 全量。参照形态以非 Europe（FAO 年度全量）为准；Europe 分支不在本次范围。
4. **`__fallback` 内部标记**：B.1 的 `computePeriodZoomPercent` 内部无交集回退，公共类型保持 `{start,end}`；若实现上需要区分"全窗(0-100)"与"无交集回退默认10年"，建议 `createDataZoom` 内部自行判断（如先算默认10年 pct，再决定是否被周期覆盖），避免向调用方暴露内部状态。
5. **测试运行方式**：确认项目测试命令（`npx vitest run` 或 `pnpm test`）与类型检查命令（`vue-tsc`），T05 按实际脚本执行。

---

## 附录：Mermaid 图（已另存）

- 类图：`docs/class-diagram.mermaid`
- 时序图：`docs/sequence-diagram.mermaid`
