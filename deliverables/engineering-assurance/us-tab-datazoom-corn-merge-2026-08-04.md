# US Tab dataZoom 统一 + 玉米图合并 + 数据一致性验证

**日期**：2026-08-04 **工作流**：工作流 4（部署前检查 / 统一改造） **参与成员**：Zhen（主理人编排）

---

## 📌 TL;DR（执行摘要）

- 整体结论：US Tab 绝大多数图表已有 dataZoom（通过 echarts-builder 底层或直接使用 createDataZoom），仅 2 个组件缺失，已修复
- 玉米供需预估 + 库存消费比合并为同一行（flex row 并排）
- 数据源一致性验证通过：之前修复的 ERS vs MARS 标注均与数据库 slug_id 一致
- 严重度分布：🔴严重 0 项 / 🟠高 0 项 / 🟡中 0 项 / 🟢低 0 项

---

## 🎯 核心结论卡片

| 项目       | 内容                                     |
| ---------- | ---------------------------------------- |
| 整体评级   | 🟢 通过                                  |
| 阻塞项数量 | 0                                        |
| 关键行动项 | 3 条                                     |
| 建议下一步 | 验证前端渲染效果，确认 dataZoom 滑块出现 |

---

## 🔧 修改内容

### 1. ErsLivestockOutlookSection — 添加 dataZoom（P0 缺失）

**文件**：`src/views/market-analysis/cattle-global/sections/us/ErsLivestockOutlookSection.vue`

**问题**：import 了 `ZOOM_GRID, createDataZoom` 但未使用，图表无缩放轴。

**修改**：

- 添加 `isMultiYear` 判断（`yearLabels.length > 24`）
- 多年度时：grid 切换为 `ZOOM_GRID`，添加 `dataZoom: createDataZoom(yearLabels)`
- 少数据时保持原 grid 不变

### 2. NassCattleOnFeedSection — 添加 dataZoom（P0 缺失）

**文件**：`src/views/market-analysis/cattle-global/sections/us/NassCattleOnFeedSection.vue`

**问题**：完全未使用 `ZOOM_GRID` 和 `createDataZoom`，图表无缩放轴。

**修改**：

- import 新增 `ZOOM_GRID, createDataZoom`
- 添加 `isMultiYear` 判断
- 多年度时：grid 切换为 `ZOOM_GRID`，添加 `dataZoom: createDataZoom(years)`

### 3. CornWasdeSection — 玉米供需预估 + 库存消费比合并一行

**文件**：`src/views/market-analysis/cattle-global/sections/us/CornWasdeSection.vue`

**修改**：

- 两个 `ChartTableCard` 从垂直堆叠改为 `flex row` 并排
- 新增 CSS：`.corn-charts-row` (flex row) + `.corn-chart-half` (flex: 1)
- 库存消费比高度从 340px 统一为 400px（与供需预估一致）

---

## ✅ 已验证：已有 dataZoom 的组件（无需修改）

以下组件通过 echarts-builder 底层（`line.ts` / `bar.ts` / `dual-axis.ts`）或直接使用 `createDataZoom` 已具备 dataZoom：

| 组件 | dataZoom 来源 |
| --- | --- |
| UsdaInventorySection | 直接使用 `createDataZoom` |
| NassInventorySection | 直接使用 `createDataZoom` |
| CftcCotSection | 直接使用 `createDataZoom`（4 个 chart） |
| FeederCattleSection | 直接使用 `createDataZoom` |
| AmsPriceSection | 直接使用 `createDataZoom` |
| BoxedBeefCutoutSection | 直接使用 `createDataZoom` |
| ColdStorageSection | 直接使用 `createDataZoom` |
| UsdaSlaughterSection | 直接使用 `createDataZoom`（3 个 chart） |
| WeeklySlaughterChart | 直接使用 `createDataZoom` |
| USDAWeeklyMeatProductionChart | 直接使用 `createDataZoom` |
| SteerPriceChart | 直接使用 `createDataZoom` |
| DroughtMonitorChart | 直接使用 `createDataZoom` |
| ErsFeedGrainsSection | 直接使用 `createDataZoom` |
| UsaPdsiSection | 直接使用 `createDataZoom` |
| NassCropProgressSection | 直接使用 `createDataZoom` |
| DirectSlaughterSection | 直接使用 `createDataZoom`（3 个 chart） |
| DailySummarySection | 直接使用 `createDataZoom`（2 个 chart） |
| CornWasdeSection | 通过 `buildWasdeChartOption` / `buildStockToUseOption` |
| CountryMidstreamSection | 通过 `use-slaughter-charts` / echarts-builder |
| CountryDownstreamSection | 通过 `buildMultiLineChart`（echarts-builder） |
| CountryTradeSection | 通过 `buildMultiLineChart` / `buildStackedBarChart`（echarts-builder） |

### 不适用 dataZoom 的组件

| 组件             | 原因                                        |
| ---------------- | ------------------------------------------- |
| FeedlotCostChart | 占位组件（MARS API Key 未配置），无实际图表 |

---

## 🔍 数据源一致性验证

### 验证方法

对比前端 `source` 标注与数据库实际 `slug_id`。

### 结果

| 组件 | 前端 source | 数据库 slug_id | 一致性 |
| --- | --- | --- | --- |
| DailySummarySection | `USDA AMS MARS` | `ams_2460` | ✅ |
| DirectSlaughterSection | `USDA AMS MARS` | `ams_2495` | ✅ |
| BoxedBeefCutoutSection | `USDA ERS` | `ers_wholesale` | ✅（已修复） |
| FeederCattleSection | `USDA ERS` | `ers_livestock` | ✅（已修复） |
| WeeklySlaughterChart | `USDA ERS` | `ers_meat_stats` | ✅（已修复） |
| USDAWeeklyMeatProductionChart | `USDA AMS Market News (SJ_LS712)` | N/A（自包含 API） | ✅（已修复） |
| AmsPriceSection | `USDA NASS Quick Stats` | N/A（wholesalePrices） | ✅（已修复） |

**结论**：所有 source 标注与数据库 slug_id 一致，无对应错误。

---

## ✅ 行动清单

| # | 行动 | 负责角色 | 紧急度 | 预期完成 |
| --- | --- | --- | --- | --- |
| 1 | 前端验证：打开 US Tab，确认 ErsLivestockOutlookSection 和 NassCattleOnFeedSection 出现 dataZoom 滑块 | 开发者 | P1 | 当日 |
| 2 | 前端验证：确认玉米供需预估和库存消费比并排显示，高度一致 | 开发者 | P1 | 当日 |
| 3 | 后续：FeedlotCostChart 配置 MARS_API_KEY 后需要为实际数据图表添加 dataZoom | 开发者 | P2 | 待 API Key 配置 |

---

## ⚠️ 待完善 / 已知局限

- FeedlotCostChart 当前为占位组件，MARS API Key 未配置，无法验证其 dataZoom
- 数据周期控制（dateRange）已通过 `cattleStore.displayDateStart/End` 在 store 层统一生效，所有组件接收的数据均为过滤后数据
- `echarts-builder` 底层的 dataZoom 使用 `isMultiYear` 条件（>24 个数据点），少量数据时不显示缩放轴——这是预期行为

---

> 本报告由工程保障团队 AI 协作生成，关键决策请由人类工程负责人复核。
