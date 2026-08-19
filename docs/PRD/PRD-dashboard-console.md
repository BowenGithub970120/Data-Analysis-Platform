# Console 数据大屏设计方案

## 1. 项目信息

| 项           | 值                                                                       |
| ------------ | ------------------------------------------------------------------------ |
| **项目名称** | `dashboard_console_screen`                                               |
| **技术栈**   | Vue 3 + TypeScript + ECharts 6 + Element Plus + Tailwind CSS（复用现有） |
| **路由路径** | `/dashboard/console`                                                     |
| **原始需求** | 结合全球肉牛与宏观分析内容，为首页设计产业全景概览数据大屏               |
| **架构方案** | 方案 C 混合方案（后端轻量摘要 API + 前端懒加载图表）                     |

---

## 2. 产品定义

### 2.1 产品目标

将当前占位的 `/dashboard/console` 首页升级为**全球肉牛产业全景概览大屏**，面向管理层用户，一屏呈现全球供需平衡、活牛价格指数、中国进口分析、宏观关联指标四大维度，支持点击跳转对应分析模块。

### 2.2 用户故事

1. **As 管理层**，我打开首页即可看到全球肉牛产业的核心指标全景（产量/贸易/价格/进口），无需在多个菜单间切换。
2. **As 管理层**，我看到地图上某国气泡异常（价格大涨/大跌），点击即可跳转该国的产业链详情页。
3. **As 管理层**，我在大屏上看到中国进口量变化趋势，点击即可进入宏观分析的进口数据Tab深入分析。

### 2.3 设计约束

- **页面高度约 720px**，1080p 屏幕无需滚动即可一览全貌
- **支持明暗双主题**，复用项目现有 Tailwind + Element Plus 主题系统
- **所有卡片/图表/气泡均可点击跳转**对应菜单/Tab
- **数据源标注**：每个指标必须标注数据来源（USDA/牧集/海关等），同一指标不同来源不可混用
- **单位隔离**：同一图表内不混用不同单位，除非显式标注双轴

---

## 3. 布局结构

大屏分 3 行布局，总高度约 720px：

```
┌─────────────────────────────────────────────────────────────────┐
│  Row 1: KPI 指标条 (80px)                                       │
│  ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐ ┌──────┐                  │
│  │产量  │ │贸易  │ │进口  │ │CPI   │ │价格  │                   │
│  └──────┘ └──────┘ └──────┘ └──────┘ └──────┘                  │
├─────────────────────────────────────────────────────────────────┤
│  Row 2: 主视觉区 (360px)                                        │
│  ┌────────┐ ┌──────────────────────┐ ┌────────┐                │
│  │价格走势│ │  全球肉牛产业地图    │ │宏观指标│                 │
│  │ (22%)  │ │       (50%)          │ │ (22%)  │                 │
│  │        │ │  世界地图 + 气泡     │ │        │                 │
│  └────────┘ └──────────────────────┘ └────────┘                │
├─────────────────────────────────────────────────────────────────┤
│  Row 3: 详情摘要区 (280px)                                      │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐                  │
│  │供需平衡摘要│ │中国进口分析│ │快捷导航    │                   │
│  └────────────┘ └────────────┘ └────────────┘                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 4. 分区详细设计

### 4.1 Row 1 — KPI 指标条（5 卡片，高 80px）

5 个等宽 KPI 卡片横向排列，每卡含：指标名、数值、单位、同比变化(↑↓)、数据来源。

| 序号 | 指标名 | 数值示例 | 单位 | 同比示例 | 数据来源 | 后端数据源 | 跳转目标 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | 全球牛肉产量 | 72.5 | 百万吨 | ↑ 1.2% YoY | USDA WASDE | `GET /cattle-global/wasde/data` | `/market-analysis/cattle-global?tab=global` |
| 2 | 全球贸易量 | 12.8 | 百万吨 | ↓ 0.5% YoY | USDA FAS | `GET /cattle-global/balance-sheet/countries` | `/market-analysis/cattle-global?tab=global` |
| 3 | 中国进口量 | 3.2 | 百万吨 | ↑ 8.5% YoY | 海关数据 / 牧集 | `GET /market-data/macro` (factor 筛选) | `/market-analysis/macro-analysis?tab=beef-import` |
| 4 | CPI 预测(次月) | 0.3 | % | ↑ 食品拉动 | SARIMAX 预测 | `GET /macro-analysis/report` | `/market-analysis/macro-analysis?tab=cpi` |
| 5 | 活牛价格指数 | 285.6 | 指数 | ↑ 5.2% YoY | 牧集 | `GET /market-data/macro` (factor 筛选) | `/market-analysis/cattle-global?tab=brazil` |

**交互**：点击整卡跳转对应页面，query 参数携带目标 Tab。

**降级策略**：任一 KPI 数据获取失败，该卡片显示 `--` + 数据来源标注，不影响其他卡片。

### 4.2 Row 2 — 主视觉区（3 列，高 360px）

#### 4.2.1 左侧（22%）— 活牛价格走势

| 项         | 值                                                                    |
| ---------- | --------------------------------------------------------------------- |
| **组件**   | `PriceTrendChart.vue`                                                 |
| **图表**   | ECharts 多线折线图                                                    |
| **数据**   | 巴西/阿根廷/美国/澳洲/乌拉圭 5 国活牛价格时间序列                     |
| **API**    | `GET /api/v1/market-data/macro` (按 factor_name 筛选各国活牛价格)     |
| **懒加载** | 通过 `EChartsWrapper` 的 `lazy: true` + IntersectionObserver          |
| **跳转**   | 点击 → `/market-analysis/cattle-global?tab=brazil`                    |
| **主题**   | 5 条线使用 `--chart-series-1` 至 `--chart-series-4` + `--chart-other` |

#### 4.2.2 中央（50%）— 全球肉牛产业地图（焦点区域）

| 项           | 值                                                                           |
| ------------ | ---------------------------------------------------------------------------- |
| **组件**     | `GlobalCattleMap.vue`                                                        |
| **图表**     | ECharts `world.json` 地图 + `scatter` 叠加层                                 |
| **气泡数据** | 15 个主要产牛国：大小=产量，颜色=价格涨跌(绿↑红↓灰无数据)                    |
| **API**      | `GET /api/v1/dashboard/console-summary` (后端新 API)                         |
| **交互**     | 鼠标 hover 显示 tooltip（国名/产量/价格/同比）；点击气泡跳转该国 Tab         |
| **跳转**     | 点击巴西气泡 → `/market-analysis/cattle-global?tab=brazil`                   |
| **国家映射** | 使用 `TAB_KEYS` 常量映射国家 ID，确保与 cattle-global 页面 Tab 一致          |
| **地图资源** | ECharts `world.json`（需确认是否已注册，若未注册需在 echarts.ts 插件中补充） |

**地图气泡数据结构**（后端 `console-summary` API 返回）：

```json
{
  "map_data": [
    {
      "country": "Brazil",
      "country_id": "brazil",
      "iso_code": "BRA",
      "production": 10.5,
      "production_unit": "百万吨",
      "price_trend_pct": 2.3,
      "price_trend_direction": "up",
      "lat": -10,
      "lng": -55
    }
  ]
}
```

**国家覆盖列表**（15 国，与 `COUNTRY_IDS` 对齐）：巴西、阿根廷、乌拉圭、美国、加拿大、澳大利亚、新西兰、欧盟、墨西哥、巴拉圭、印度、日本、韩国、南非、英国

#### 4.2.3 右侧（22%）— 宏观关联指标

| 项         | 值                                                                |
| ---------- | ----------------------------------------------------------------- |
| **组件**   | `MacroIndicatorPanel.vue`                                         |
| **展示**   | 3 个迷你指标条 + 当前值 + 迷你进度条                              |
| **指标 1** | BDI 航运指数 — API: `GET /cattle-global/shipping/getLatestPrices` |
| **指标 2** | CME 活牛期货 — API: `GET /market-data/overseas/cepea/cme/prices`  |
| **指标 3** | CPI 预测值 — API: `GET /macro-analysis/report` (取 forecast 末值) |
| **跳转**   | 点击 → `/market-analysis/macro-analysis?tab=cpi`                  |

### 4.3 Row 3 — 详情摘要区（3 列，高 280px）

#### 4.3.1 左侧 — 全球供需平衡摘要

| 项       | 值                                                                             |
| -------- | ------------------------------------------------------------------------------ |
| **组件** | `BalanceSheetSummary.vue`                                                      |
| **图表** | ECharts 分组柱状图                                                             |
| **数据** | Top 6 产消国（巴西/美国/欧盟/中国/阿根廷/印度）的产量/消费/出口/进口           |
| **API**  | `GET /cattle-global/balance-sheet/countries` + `GET /cattle-global/wasde/data` |
| **跳转** | 点击 → `/market-analysis/cattle-global?tab=global`                             |

#### 4.3.2 中间 — 中国进口分析

| 项       | 值                                                            |
| -------- | ------------------------------------------------------------- |
| **组件** | `ChinaImportChart.vue`                                        |
| **图表** | 上：来源国结构饼图；下：月度进口量趋势折线                    |
| **数据** | 饼图：巴西/阿根廷/澳洲/乌拉圭/其他 占比；折线：近 12 月进口量 |
| **API**  | `GET /api/v1/market-data/macro` (factor 筛选进口相关指标)     |
| **跳转** | 点击 → `/market-analysis/macro-analysis?tab=beef-import`      |

#### 4.3.3 右侧 — 快捷导航

| 项         | 值                                              |
| ---------- | ----------------------------------------------- |
| **组件**   | `QuickNavGrid.vue`                              |
| **展示**   | 4 个 2×2 卡片网格                               |
| **入口 1** | 全球肉牛分析 → `/market-analysis/cattle-global` |
| **入口 2** | 宏观分析 → `/market-analysis/macro-analysis`    |
| **入口 3** | 市场洞察 → `/market-analysis/insight`           |
| **入口 4** | 牛肉资讯 → `/market-analysis/beef-articles`     |

---

## 5. 后端 API 设计

### 5.1 新增 API — Console 摘要端点

```
GET /api/v1/dashboard/console-summary
```

**职责**：聚合 KPI 指标 + 地图气泡数据，返回轻量 JSON。图表详情数据由前端复用现有 API 懒加载获取。

**后端实现位置**：`backend/src/apps/dashboard/api/controllers.py`（已有 dashboard DDD app）

**响应结构**：

```json
{
  "kpi": {
    "global_production": {
      "value": 72.5,
      "unit": "百万吨",
      "yoy_pct": 1.2,
      "yoy_direction": "up",
      "source": "USDA WASDE",
      "year": "2026"
    },
    "global_trade": {
      "value": 12.8,
      "unit": "百万吨",
      "yoy_pct": -0.5,
      "yoy_direction": "down",
      "source": "USDA FAS",
      "year": "2026"
    },
    "china_import": {
      "value": 3.2,
      "unit": "百万吨",
      "yoy_pct": 8.5,
      "yoy_direction": "up",
      "source": "海关数据",
      "year": "2026"
    },
    "cpi_forecast": {
      "value": 0.3,
      "unit": "%",
      "direction": "up",
      "source": "SARIMAX",
      "note": "食品拉动"
    },
    "live_cattle_index": {
      "value": 285.6,
      "unit": "指数",
      "yoy_pct": 5.2,
      "yoy_direction": "up",
      "source": "牧集"
    }
  },
  "map_data": [
    {
      "country": "Brazil",
      "country_id": "brazil",
      "iso_code": "BRA",
      "production": 10.5,
      "production_unit": "百万吨",
      "price_trend_pct": 2.3,
      "price_trend_direction": "up",
      "lat": -10,
      "lng": -55
    }
  ]
}
```

**后端数据聚合策略**：

- 使用 `asyncio.gather(*tasks, return_exceptions=True)` 并发聚合各数据源
- 任一数据源失败返回 `null`，不影响其他字段
- 结果缓存 5 分钟（复用现有 `backend/core/cache.py`）
- WASDE 数据：查询 `cattle_usa.db` 中 wasde 表最新年份数据
- FAS 贸易数据：查询 `cattle_global.db` 中 balance_sheet 表
- 牧集数据：查询 `market_prices.db` 中 `mooket_macro_data` 表最新记录
- CPI 预测：调用 `macro_analysis` 模块的缓存结果（`/macro-analysis/cached-result`）

### 5.2 前端 API 层扩展

在 `src/api/dashboard.ts` 中新增：

```typescript
/** Console 大屏摘要数据 */
export interface ConsoleSummary {
  kpi: {
    global_production: KpiItem
    global_trade: KpiItem
    china_import: KpiItem
    cpi_forecast: KpiItem
    live_cattle_index: KpiItem
  }
  map_data: MapBubbleData[]
}

export async function fetchConsoleSummary(): Promise<ConsoleSummary> {
  // 调用 GET /api/v1/dashboard/console-summary
  // 失败时返回带 null 值的默认结构
}
```

---

## 6. 前端组件结构

### 6.1 目录结构

```
src/views/dashboard/console/
├── index.vue                        # 主容器，组合所有模块
├── composables/
│   └── useConsoleData.ts            # 数据获取（console-summary API + 懒加载图表数据）
├── modules/
│   ├── KpiStrip.vue                 # Row1: 5 个 KPI 卡片
│   ├── PriceTrendChart.vue          # Row2 左: 活牛价格多线折线图
│   ├── GlobalCattleMap.vue          # Row2 中: 世界地图 + 气泡（核心组件）
│   ├── MacroIndicatorPanel.vue      # Row2 右: 宏观指标迷你条
│   ├── BalanceSheetSummary.vue      # Row3 左: 供需平衡分组柱状图
│   ├── ChinaImportChart.vue         # Row3 中: 进口饼图 + 趋势线
│   └── QuickNavGrid.vue             # Row3 右: 快捷导航卡片
└── types.ts                         # 大屏专用类型定义
```

### 6.2 主容器 index.vue 职责

- 调用 `useConsoleData()` 获取 KPI + 地图数据
- 布局 3 行网格，分配高度
- 将数据分发给各子组件
- 处理全局 loading 状态（骨架屏）

### 6.3 useConsoleData.ts 职责

```typescript
export function useConsoleData() {
  const summary = ref<ConsoleSummary | null>(null)
  const loading = ref(true)

  // 1. 首屏：调用 console-summary API 获取 KPI + 地图数据
  // 2. 图表详情数据：各图表组件内部自行调用现有 API（懒加载）

  onMounted(async () => {
    summary.value = await fetchConsoleSummary()
    loading.value = false
  })

  return { summary, loading }
}
```

### 6.4 图表组件复用策略

所有图表组件复用 `src/views/market-analysis/_shared/EChartsWrapper.vue`：

- 设置 `lazy: true` 启用 IntersectionObserver 懒加载
- 通过 `chartEvents` 注册 click 事件实现跳转
- ECharts option 通过 composable 函数生成（参考 `use-*-charts.ts` 模式）

### 6.5 主题适配

- ECharts 颜色通过 `getCssVar()` 读取 CSS 变量，自动适配明暗主题
- 卡片背景使用 Tailwind 的 `bg-white dark:bg-gray-800` 等暗色类
- 地图区域颜色使用 `geo.itemStyle.areaColor` 绑定 CSS 变量

---

## 7. 跳转路由映射

| 大屏区域 | 跳转路径 | query 参数 | 目标页面行为 |
| --- | --- | --- | --- |
| KPI 卡片 1-2 | `/market-analysis/cattle-global` | `?tab=global` | 选中"全球供需平衡表"Tab |
| KPI 卡片 3 | `/market-analysis/macro-analysis` | `?tab=beef-import` | 选中"进口数据"Tab |
| KPI 卡片 4 | `/market-analysis/macro-analysis` | `?tab=cpi` | 选中"国内市场分析"Tab |
| KPI 卡片 5 | `/market-analysis/cattle-global` | `?tab=brazil` | 选中"巴西"Tab |
| 价格走势图 | `/market-analysis/cattle-global` | `?tab=brazil` | 选中"巴西"Tab |
| 地图气泡(巴西) | `/market-analysis/cattle-global` | `?tab=brazil` | 选中"巴西"Tab |
| 地图气泡(美国) | `/market-analysis/cattle-global` | `?tab=usa` | 选中"美国"Tab |
| 地图气泡(其他) | `/market-analysis/cattle-global` | `?tab={country_id}` | 选中对应国家 Tab |
| 宏观指标面板 | `/market-analysis/macro-analysis` | `?tab=cpi` | 选中"国内市场分析"Tab |
| 供需平衡摘要 | `/market-analysis/cattle-global` | `?tab=global` | 选中"全球供需平衡表"Tab |
| 中国进口分析 | `/market-analysis/macro-analysis` | `?tab=beef-import` | 选中"进口数据"Tab |
| 快捷导航-肉牛 | `/market-analysis/cattle-global` | — | 默认 Tab |
| 快捷导航-宏观 | `/market-analysis/macro-analysis` | — | 默认 Tab |
| 快捷导航-洞察 | `/market-analysis/insight` | — | 默认页面 |
| 快捷导航-资讯 | `/market-analysis/beef-articles` | — | 默认页面 |

**目标页面适配**：cattle-global 和 macro-analysis 页面需读取 `route.query.tab`，在 `onMounted` 中自动切换到对应 Tab。若 query 中无 tab 参数，使用默认 Tab。

---

## 8. 数据约束与一致性

### 8.1 数据源标注规则

- 每个 KPI 卡片必须显示数据来源缩写（如 "USDA WASDE"）
- 图表 tooltip 中必须包含数据来源字段
- 同一指标使用不同数据源时必须显式标注（如"活牛价格指数(牧集)"）

### 8.2 单位隔离规则

- 全球产量/贸易量/进口量统一使用"百万吨"（USDA 口径）
- 活牛价格指数无单位时标注"指数"
- CPI 预测使用百分比"%"
- BDI/CME 等宏观指标各自原始单位，不合并到同一图表

### 8.3 国家 ID 映射

使用 `src/types/cattle-global/common.ts` 中的 `COUNTRY_IDS` 常量作为国家 ID 单一真相来源，确保大屏与 cattle-global 页面的 Tab 切换一致。

---

## 9. 降级与容错

| 场景                 | 降级策略                                           |
| -------------------- | -------------------------------------------------- |
| console-summary 失败 | KPI 显示 `--`，地图显示空地图 + "数据加载失败"提示 |
| 价格走势 API 失败    | 图表区域显示"暂无数据"占位                         |
| 地图 world.json 失败 | 回退为分组柱状图（按国家产量排名）                 |
| 任一图表 API 超时    | EChartsWrapper 显示骨架屏 8s 后切换为"暂无数据"    |
| CPI 预测无缓存结果   | KPI 卡片显示"预测中..."，不阻塞其他 KPI            |

---

## 10. 实现优先级

### P0 — 必须实现（核心体验）

| ID   | 需求                     | 说明                            |
| ---- | ------------------------ | ------------------------------- |
| P0-1 | 后端 console-summary API | 聚合 KPI + 地图数据，5 分钟缓存 |
| P0-2 | KPI 指标条               | 5 卡片 + 跳转                   |
| P0-3 | 全球肉牛产业地图         | ECharts 地图 + 气泡 + 点击跳转  |
| P0-4 | 快捷导航                 | 4 个入口卡片                    |
| P0-5 | index.vue 主容器         | 布局 + 数据分发 + 骨架屏        |

### P1 — 应该实现（体验增强）

| ID   | 需求              | 说明                                          |
| ---- | ----------------- | --------------------------------------------- |
| P1-1 | 活牛价格走势图    | 多线折线图 + 懒加载                           |
| P1-2 | 宏观指标面板      | 3 个迷你指标条                                |
| P1-3 | 供需平衡摘要图    | 分组柱状图                                    |
| P1-4 | 中国进口分析图    | 饼图 + 折线图                                 |
| P1-5 | 目标页面 Tab 适配 | cattle-global / macro-analysis 读取 query.tab |

### P2 — 锦上添花（后续迭代）

| ID   | 需求          | 说明                   |
| ---- | ------------- | ---------------------- |
| P2-1 | 数据刷新按钮  | 手动刷新 KPI + 地图    |
| P2-2 | 大屏全屏模式  | F11 式全屏展示         |
| P2-3 | 自动轮播      | 地图气泡按时间动画播放 |
| P2-4 | 导出 PDF 报告 | 大屏一键导出           |

---

## 11. 地图资源确认事项

需确认 ECharts `world.json` 地图资源是否已在 `src/plugins/echarts.ts` 中注册：

- **若已注册**：直接使用 `echarts.registerMap('world', worldJson)`
- **若未注册**：需在 `echarts.ts` 中补充 `import worldJson from 'echarts/map/json/world.json'` 并注册，或从 CDN 加载

ECharts 6 可能不再内置 `echarts/map`，需使用 `@svgdotjs` 或自行引入 GeoJSON。备选方案：使用 `echarts.use()` 注册 `GeoComponent`，从 `https://cdn.jsdelivr.net/npm/echarts@6/map/json/world.json` 懒加载。

---

## 12. 技术风险与缓解

| 风险 | 缓解措施 |
| --- | --- |
| ECharts 6 不内置 world.json | 提前验证地图资源可用性；备选方案使用 D3 + SVG 自绘世界地图 |
| console-summary 后端聚合查询慢 | 使用 5 分钟缓存；异步非阻塞；各查询独立超时 3s |
| 牧集数据 factor_name 不固定导致筛选困难 | 在后端维护 factor_name 映射表，前端不直接依赖 factor_name |
| 地图气泡坐标与 ECharts geo 坐标系不匹配 | 使用标准的 lat/lng → geo 坐标转换，或直接使用 `coord` 属性 |
| 目标页面不支持 query.tab 参数 | P1 阶段在 cattle-global / macro-analysis 添加 query 读取逻辑 |

---

## 附录 A：现有可复用资源

| 资源 | 路径 | 复用方式 |
| --- | --- | --- |
| EChartsWrapper | `src/views/market-analysis/_shared/EChartsWrapper.vue` | 图表懒加载容器 |
| ChartTableCard | `src/views/market-analysis/_shared/ChartTableCard.vue` | 图表+表格组合卡片 |
| dashboard.ts API 层 | `src/api/dashboard.ts` | 扩展 console-summary |
| cattle-global API | `src/api/market/cattle-global.ts` | 图表详情数据 |
| macro-analysis API | `src/api/market/macro-analysis.ts` | CPI 预测数据 |
| macro-data API | `src/api/market/macro-data.ts` | 牧集宏观数据 |
| shipping API | `src/api/market/shipping.ts` | BDI 航运指数 |
| overseas-live-cattle API | `src/api/market/overseas-live-cattle.ts` | CME 活牛期货 |
| COUNTRY_IDS 常量 | `src/types/cattle-global/common.ts` | 国家 ID 映射 |
| TAB_KEYS 常量 | `src/views/market-analysis/cattle-global/constants.ts` | Tab 标识映射 |
| echarts.ts 插件 | `src/plugins/echarts.ts` | ECharts 按需导入 |
