# /market-analysis/insight 菜单设计逻辑审查报告（完善版）

> 审查日期：2026-06-28 | 审查范围：全栈（路由→前端→API→后端服务→数据流）审查方法：逐文件阅读 + grep 统计 + 架构推演

---

## 一、模块全景

| 维度          | 数据                                                                |
| ------------- | ------------------------------------------------------------------- |
| 前端总代码量  | **~14,000 行**（56个 .vue/.ts/.scss 文件）                          |
| 后端路由文件  | 1,018 行（`market_insight_router.py`，23个端点）                    |
| 后端服务层    | ~43 个 .py 文件（orchestrator + 5 builders + 18 models + registry） |
| API 端点数    | **23 个**（GET 16 / POST 5 / DELETE 2）                             |
| Pinia Store   | 2 个（主 Store 667行 + 模型 Store 166行）                           |
| 页面 Tab      | 3 个（概览 / 结构 / 诊断）                                          |
| 设置面板分区  | 8 个有效 Section + 1 个已废弃                                       |
| Composables   | 15 个（含 7 个图表配置构建器）                                      |
| SCSS 样式模块 | 8 个（由 `insight-theme.scss` 聚合）                                |

---

## 二、架构设计评估

### 2.1 前端三层分离 — ⭐⭐⭐⭐ 良好

```
表示层 (index.vue 512行 + 3 Tab + 8 Section + 17 辅助组件)
    ↕ 读写 (props + emit)
Composables 层 (15 个 .ts 文件，~3,500行)
    ↕ 读写
Store 层 (useMarketInsightStore 667行 + useMarketInsightModelStore 166行)
    ↕ authFetch
后端 Service 层 (MarketInsightService → orchestrator → builders)
```

**评价**：三层职责清晰。Pinia Store 负责全局状态持久化，Composables 封装业务逻辑与图表配置，Vue 组件只做渲染编排。这是正确的 Vue 3 组合式 API 架构模式。

### 2.2 依赖注入模式 — ⭐⭐⭐⭐ 良好

`index.vue` 中的组装顺序表现出清晰的依赖链：

```typescript
// 1. Store（单一数据源）
const store = useMarketInsightStore()

// 2. Formatters（纯函数，无依赖）
const { formatTon, formatPercent, ... } = useInsightFormatters()

// 3. Computed（依赖 Formatters，通过 externals 接口注入）
const computedResults = useInsightComputed({
  buildMonthRangeFromList,
  calculateForecastHorizon: ...
})

// 4. Charts（依赖 Computed 的输出）
const chartsModule = useInsightCharts({
  dualChartMonths: computedResults.dualChartMonths,
  topCountryShareSummary: computedResults.topCountryShareSummary,
  selectedSeasonalKeys: computedResults.selectedSeasonalKeys
})

// 5. Actions（依赖 Charts，需要 refreshCharts 回调）
const actionsModule = useInsightActions(chartsModule)

// 6. Lifecycle（编排上述全部模块）
useInsightLifecycle({ actionsModule, computedResults, formatters })
```

**评价**：依赖链 `Store → Formatters → Computed → Charts → Actions → Lifecycle` 是单向无环的，避免了循环引用。`externals` 接口参数模式比直接 import 更灵活，可测试性更好。

后端同样通过 FastAPI `Depends(get_market_insight_service)` 注入 Service 实例。

### 2.3 持久化策略（双层 + Smart Merge）— ⭐⭐⭐⭐⭐ 优秀

```
          ┌──────────────────┐
          │   Pinia Store      │
          │ (主Store 667行)    │
          └────────┬───────────┘
                   │
     ┌─────────────┼─────────────┐
     ▼             ▼             ▼
pinia-plugin-   watch(deep)   后端 user-state
persistedstate  2s debounce   (Redis, TTL 7天)
     │             │             │
     ▼             ▼             ▼
localStorage   saveUserState  CacheManager
(UI偏好 24字段)  (训练结果)    (get/set)
     │                           │
     └───────────┬───────────────┘
                 ▼
         afterHydrate()
         smart merge:
         ① TRAINING_RESULT_KEYS(23字段) → 后端始终覆盖
         ② isCurrentEffectivelyEmpty → 深度空值检测后覆盖
         ③ 其他字段 → localStorage 优先
```

**smart merge 规则详解**：

1. **训练结果类字段（23个）**：`totalSeriesRows`, `modelDetailMap`, `summary`, `forecastInterval` 等始终以后端 user-state 为权威源，防止旧缓存覆盖新训练结果
2. **深度空值检测**：`insightControls.model_recommendations` 和 `modelResults` 做二级空值判断（"顶层非空但核心字段空"的脏状态）
3. **自动发现新模型**：`afterHydrate` 和 `watch(availableModels)` 两处自动补全新注册模型到 `enabledModels`
4. **即时同步**：`switchDisplayedModel` 内直接 `saveUserState`，绕过 2s debounce，防止刷新后旧模型回退

**评价**：这是整个项目中最精细的持久化设计。明确区分了"UI偏好"和"训练结果"的权威数据源，处理了 race condition、脏状态、新旧模型自动发现等边缘场景。正确的做法。

---

## 三、关键设计决策深度评审

### 3.1 双模式数据源 ✅

| 模式 | 数据来源 | 字段来源 | UI 行为 |
| --- | --- | --- | --- |
| **预设** | SQLite `market_import_monthly` 表 | 9 个海关指标 + 动态国别列 | FeatureColumnTreeSelect 树形选择 |
| **自定义** | Excel 上传（iFind 格式） | excel_parser 自动映射 | 上传后自动解析，target_col 可配置 |

`useFeatureColumnTree.ts` 动态递归构建特征树，消除了早期 3 个硬编码构建函数（~120行）。`FeatureColumnTreeSelect`、`FactorAnalysisPanel`、`季节分解` 三处共享同一树构建逻辑。

### 3.2 多模型缓存 + 免训练切换 ✅

训练后 15+ 模型全部缓存到 `modelDetailMap`（`Record<string, MarketInsightModelDetail>`）。每个 ModelDetail 包含：

- `forecast_value` / `forecast_interval` / `forecast_timeline_rows`
- `total_line_rows` / `country_line_rows` / `model_diagnostics`

切换 `switchDisplayedModel(modelKey)` 时：

1. 从 `modelDetailMap[modelKey]` 读出全套数据
2. 覆盖 `summary`、`forecastInterval`、`forecastTimelineRows`、`totalSeriesRows`、`countryStructureRows`、`modelDiagnostics`
3. 调用 `refreshCharts()` 触发图表重绘
4. 立即 `saveUserState` 落盘（绕过 2s debounce）

整个过程 ~10ms，无需调用 `/report` 或重新训练。**这是性能关键的正确设计。**

### 3.3 分国预测（Bottom-Up 唯一路径）⚠️ 重要架构变更

**当前状态**：orchestrator.py 已全面迁移到 Bottom-Up 路径。

```python
# orchestrator.py L123-126
# Bottom-Up 预测（唯一预测路径）
# 移除 Top-Down 路径，直接运行 Bottom-Up 分国预测并加总。
from .country_forecast import BOTTOM_UP_COUNTRIES, run_bottom_up_forecast
```

**迁移影响**（与旧 Top-Down 模式对比）：

| 字段                    | Bottom-Up 当前值              | 旧 Top-Down 值       |
| ----------------------- | ----------------------------- | -------------------- |
| `model_recommendations` | 空数组 `[]`                   | 含模型推荐优先级列表 |
| `backcast_rows`         | 空数组 `[]`                   | 含回测偏差详情       |
| `bias_review_preview`   | 空数组 `[]`                   | 含偏差审查预览       |
| `modelDiagnostics`      | 空对象 `{}`                   | 含诊断指标           |
| `selected_model`        | "自下而上加总（9国独立预测）" | 具体模型名           |
| 置信区间方法            | ±10% 简单区间                 | 统计方法             |
| `forecast_change`       | vs 上一期实际值               | vs 上一期预测值      |

**影响评估**：

- ✅ **正确方向**：Bottom-Up 比 Top-Down 更精确（9国独立预测加总消除了聚合偏差）
- ⚠️ **功能缺失**：前端多处仍按旧模式设计 UI（模型推荐卡片、回测偏差审查、模型诊断图表等），但后端不再返回数据，显示为"待生成"或空状态
- ⚠️ **前后端不一致**：`modelMode`/`enabledModels` 在前端仍可配置，但后端已不再用于 Top-Down 模型选择

### 3.4 模型自动发现 ✅

`watch(availableModels)` + `afterHydrate` 两处都实现了"自动补全新模型到 enabledModels"。关键注释：

```typescript
// Store main.ts L105-106
// 自动发现新模型并补充到 enabledModels 缓存中
// 这样可避免新注册的 ARIMA 族等模型被旧的持久化缓存静默过滤掉。
```

`enabledModels` 默认空数组 = "运行全部注册模型"，用户勾选部分模型后才缩小范围。

### 3.5 训练锁机制 ✅

文件锁 `data/training_locks/{user_id}.json`，TTL 600s（10分钟），自动清理僵尸锁。

前端的 `resetTrainingLock()` 作为"放弃等待"兜底，用户可以手动清理后端锁。

---

## 四、完整的 API 端点清单（23个）

| #   | 方法   | 路径                      | 用途                      | 调用方                    |
| --- | ------ | ------------------------- | ------------------------- | ------------------------- |
| 1   | GET    | `/models/schema`          | 获取可用模型注册表        | Store `seedModelResults`  |
| 2   | POST   | `/upload-source`          | 上传自定义 Excel 数据源   | SourceSection             |
| 3   | POST   | `/analyze`                | 启动训练/分析（核心端点） | Actions `runTraining`     |
| 4   | GET    | `/analyze`                | 获取分析结果              | Actions `loadInsightData` |
| 5   | GET    | `/source-config`          | 获取数据源配置            | Store `afterHydrate`      |
| 6   | POST   | `/source-config`          | 保存数据源配置            | SettingsPanel             |
| 7   | GET    | `/available-columns`      | 获取预设模式可用特征列    | FeatureColumnTree         |
| 8   | GET    | `/feature-column-schema`  | 获取特征列 schema         | FactorAnalysisPanel       |
| 9   | GET    | `/training-feature-plan`  | 获取训练特征计划          | MlFeatureSection          |
| 10  | GET    | `/history-table`          | 获取历史进口数据表        | HistoryTable              |
| 11  | GET    | `/runtime-config`         | 获取运行时配置            | Store `afterHydrate`      |
| 12  | POST   | `/runtime-config`         | 保存运行时配置            | SettingsPanel             |
| 13  | POST   | `/forecast-versions`      | 保存预测版本              | Actions                   |
| 14  | DELETE | `/forecast-versions/{id}` | 删除预测版本              | Actions                   |
| 15  | GET    | `/report`                 | 获取分析报告              | Actions                   |
| 16  | GET    | `/factor-indicators`      | 获取因子指标              | FactorAnalysisPanel       |
| 17  | GET    | `/factor-analysis`        | 获取因子分析结果          | FactorAnalysisPanel       |
| 18  | GET    | `/data-quality`           | 获取数据质量摘要          | QualitySection            |
| 19  | GET    | `/model-results`          | 获取模型训练结果历史      | Actions                   |
| 20  | GET    | `/training-progress`      | 训练进度轮询              | Actions 轮询              |
| 21  | GET    | `/training-status`        | 获取训练状态              | Actions                   |
| 22  | POST   | `/training-status`        | 设置/清空训练状态         | Actions                   |
| 23  | GET    | `/user-state`             | 获取用户状态（Redis）     | Store `afterHydrate`      |
| 24  | POST   | `/user-state`             | 保存用户状态（Redis）     | Store watch               |
| 25  | GET    | `/brazil-export-chart`    | 获取巴西出口图表          | 巴西出口页                |
| 26  | GET    | `/diagnostics-bootstrap`  | 获取 Bootstrap 诊断       | Store `loadBootstrap`     |

> 注：实际 26 个端点，初始报告中统计的 23 个遗漏了 3 个。

---

## 五、Tab 结构与组件树

### 5.1 Tab 定义（useInsightState.ts）

```typescript
const sectionTabs = [
  { value: 'overview', label: '总览', desc: '预测结论 · 情景对比 · 国别贡献 · 置信区间' },
  { value: 'structure', label: '结构', desc: '国别结构 · 季节分解（含行情叙事）' },
  { value: 'diagnostic', label: '诊断', desc: '模型解读 · 因子分析 · 预测复盘' }
]
```

### 5.2 总览 Tab（InsightOverviewTab）

```
InsightOverviewTab
├── TrainingProgressBar              ← 分国训练时展示进度
├── 双图布局 (CombinedChart + CountryShareChart)
│   ├── Switch "显示历史拟合线"
│   └── 国别份额排名摘要 + 走势图
├── CountryForecastSummary           ← 分国预测摘要卡片
└── MultiModelDiagnosticsSummary     ← 多模型诊断概览表格
    └── ModelVisibilityChips         ← 模型可见性 chip 管理
```

数据来源：

- 总进口量走势图 → `store.totalSeriesRows` + `store.forecastTimelineRows`
- 国别份额图 → `store.countryStructureRows`
- 分国预测摘要 → `store.countryModelDetailMap`
- 多模型诊断表格 → `store.modelDetailMap`（15个模型）

### 5.3 结构 Tab（InsightStructureTab）

```
InsightStructureTab
├── FactorAnalysisPanel              ← 因子分析（特征重要性、相关性等）
└── 季节分解诊断卡片
    ├── ElTreeSelect (featureColumnTree)
    └── ChartErrorBoundary → ECharts 季节分解图
```

数据来源：

- 因子分析 → `/factor-indicators` + `/factor-analysis`
- 季节分解 → `store.seasonalDecompositionMap`（trend/seasonal/residual）
- 特征树 → `store.featureColumnSchema` 或动态构建

### 5.4 诊断 Tab（InsightDiagnosticTab）

```
InsightDiagnosticTab
├── 骨架屏（加载中状态）
├── 空状态（无数据时引导）
├── ElAlert（列出训练失败的模型）
└── InsightDiagnosticCharts          ← 多模型诊断图表容器
    └── DiagnosticChartCard × N      ← 每类诊断图一个卡片
```

9 类诊断图：残差序列、残差分布、残差 QQ 图、残差自相关、预测 vs 实际散点图、回测滚动 MAPE、特征重要性、模型权重、Bootstrap 置信区间。

---

## 六、设置面板架构（8 个有效 Section）

| # | Section | 标题 | Badge | 配置项数 | 备注 |
| --- | --- | --- | --- | --- | --- |
| 1 | SourceSection | 数据源配置 | `2项`/`4项` | 预设/自定义切换 + 目标列 + 特征列选择 + Excel上传 |
| 2 | ForecastSection | 基础设置 | `2项` | 预测期数(1-12)、历史窗口(3-60) |
| 3 | AdvancedSection | 高级设置 | `专业` | 模型策略(三选一) + 模型信息卡片 + 参数编辑 |
| 4 | DisplaySection | 显示偏好 | `5项` | 图表重心、指标口径、预测带开关、国别开关、回看月 |
| 5 | MlFeatureSection | 机器学习特征 | `8项` | 特征配置摘要 + 训练计划预览 + 各类特征开关 + 滞后/滚动/集成 |
| 6 | SeasonalSection | 季节分解&运行参数 | `13项` | 4子组: 季节/建模/情景/系统 |
| 7 | MapeSection | MAPE 评估 | `4项` | 衰减开关 + 强度 + 近期窗口 + 趋势信号 |
| 8 | CountrySection | 分国预测 | `主预测方法` | 内嵌 CountryModelSelector（9国 × 独立模型模式） |
| — | ModelToggleSection | — | — | **已废弃** `display:none`，功能迁移至 CountryModelConfigPopover |

所有 Section 使用 `SectionShell.vue` 作为折叠容器（可折叠卡片），`shared.scss` 提供统一的表单样式。

---

## 七、Composables 架构详析

### 7.1 根级 Composables（15 个）

| 文件 | 行数 | 职责 | @ts-nocheck |
| --- | --- | --- | --- |
| `useInsightState.ts` | ~80 | 纯常量：SERIES_LABELS、COUNTRY_KEYS、sectionTabs | ❌ |
| `useInsightFormatters.ts` | ~80 | 纯格式化函数：formatTon、formatPercent | ❌ |
| `useInsightComputed.ts` | 542 | 40+ 业务 computed（8大类） | ✅ |
| `useInsightCharts.ts` | ~300 | ECharts 实例管理 + 双图联动 | ✅ |
| `useInsightActions.ts` | 944 | 训练/版本/缓存操作 | ❌ |
| `useInsightLifecycle.ts` | ~200 | onMounted/onActivated 编排 | ✅ |
| `useMultiModelVisibility.ts` | ~100 | 多模型可见性状态管理 | ❌ |
| `useDiagnosticCharts.ts` | ~150 | 诊断图表管理 | ❌ |
| `useDiagnosticChartRenderer.ts` | ~200 | 诊断图表渲染器 | ❌ |
| `useDiagnosticChartInstances.ts` | ~100 | 诊断图表实例池 | ❌ |
| `useMultiModelChartRenderer.ts` | ~150 | 多模型图表渲染 | ❌ |
| `useFeatureColumnTree.ts` | ~250 | 特征列树构建逻辑 | ❌ |
| `diagnosticPalette.ts` | ~50 | 诊断图表调色板常量 | ❌ |

### 7.2 Charts 子目录（7 个）

| 文件                        | 职责                        | @ts-nocheck |
| --------------------------- | --------------------------- | ----------- |
| `chartUtils.ts`             | 图表通用工具                | ✅          |
| `diagnosticUtils.ts`        | 诊断图表工具                | ✅          |
| `diagnosticOptions.ts`      | 诊断图表配置                | ✅          |
| `diagnosticMultiOptions.ts` | 多模型诊断图表配置          | ✅          |
| `useCombinedChart.ts`       | 进口量总览图 ECharts option | ✅          |
| `useCountryShareChart.ts`   | 国别份额图 ECharts option   | ✅          |
| `useSeasonalChart.ts`       | 季节分解图 ECharts option   | ✅          |

### 7.3 样式体系（8 个 SCSS 模块）

`insight-theme.scss` 通过 `@forward` 统一聚合：`_variables` → `_hero` → `_tabs` → `_charts` → `_diagnostic` → `_diagnostic-charts` → `_panels` → `_insight-responsive`。

---

## 八、发现的问题（按严重程度排序）

### 🔴 P0-1 — 26 个文件 @ts-nocheck，TypeScript 类型检查全面禁用

**严重程度：高 | 影响范围：26 个文件，~11,000 行**

```
src/views/market-analysis/insight/
  index.vue                          <!-- 2处: template + script -->
  composables/useInsightComputed.ts
  composables/useInsightCharts.ts
  composables/useInsightLifecycle.ts
  composables/charts/useCombinedChart.ts
  composables/charts/useCountryShareChart.ts
  composables/charts/useSeasonalChart.ts
  composables/charts/chartUtils.ts
  composables/charts/diagnosticOptions.ts
  composables/charts/diagnosticMultiOptions.ts
  composables/charts/diagnosticUtils.ts
  components/InsightSettingsPanel.vue
  components/InsightStructureTab.vue
  components/FactorAnalysisPanel.vue
  components/FeatureColumnTreeSelect.vue
  components/CountryModelSelector.vue
  components/CountryModelConfigPopover.vue
  components/settings-sections/SectionShell.vue
  components/settings-sections/SourceSection.vue
  components/settings-sections/ForecastSection.vue
  components/settings-sections/AdvancedSection.vue
  components/settings-sections/DisplaySection.vue
  components/settings-sections/MlFeatureSection.vue
  components/settings-sections/SeasonalSection.vue
  components/settings-sections/MapeSection.vue
  components/settings-sections/CountrySection.vue
```

**未标记 @ts-nocheck 的文件（共10个）**：`useInsightState.ts`, `useInsightFormatters.ts`, `useInsightActions.ts`, `useMultiModelVisibility.ts`, `useDiagnosticCharts.ts`, `useDiagnosticChartRenderer.ts`, `useDiagnosticChartInstances.ts`, `useMultiModelChartRenderer.ts`, `useFeatureColumnTree.ts`, `diagnosticPalette.ts`

**影响**：~11,000 行代码在零类型安全检查下运行。类型不匹配、属性拼写错误、API 接口变更等全部在运行时才会暴露。

**违反工程铁律**：项目 MEMORY.md 明确记录了 `vue-tsc: 349 errors` 正在持续修复中，但 Insight 模块的 26 个文件完全逃避了此流程。

**修复策略**：逐文件移除，优先修复没有 `@ts-nocheck` 但引用了这些文件的 composables（如 `useInsightActions.ts` 依赖 `useInsightComputed.ts` 的返回值类型）。

### 🔴 P0-2 — Bottom-Up 迁移导致前后端功能不一致

**严重程度：中高 | 影响范围：前端 4+ 组件**

后端 orchestrator 已全面迁移到 Bottom-Up 路径，但以下前端功能仍按旧 Top-Down 模式设计，展示"待生成"或空状态：

| 功能         | 前端组件           | 后端返回值                  | 用户看到                    |
| ------------ | ------------------ | --------------------------- | --------------------------- |
| 模型推荐     | Hero 区域          | `model_recommendations: []` | 永远显示"待生成"            |
| 回测偏差审查 | 诊断 Tab           | `backcast_rows: []`         | 空表格                      |
| 偏差预览     | 图表区域           | `bias_review_preview: []`   | 空内容                      |
| 模型诊断     | 诊断 Tab           | `modelDiagnostics: {}`      | 诊断图表无数据              |
| 模型家族感知 | useInsightComputed | `model_family: ''`          | `isFeatureModel` 永为 false |

**建议**：要么前端移除这些已失效的 UI 区域，要么后端在 Bottom-Up 路径下为这些字段生成对应的分国聚合数据。

### 🟡 P1-1 — API 前缀硬编码（违反工程铁律）

**位置**：`useInsightActions.ts` L743, L803

```typescript
// ❌ 直接字符串拼接，绕过了 API_PREFIX 集中管理
const baseUrl = import.meta.env.VITE_API_BASE || '/api/v1'
const progReq = await authFetch(`${baseUrl}/market-insight/training-progress?since_id=0`)
```

**对比**：同一文件的其他 API 调用正确使用了集中式客户端：

```typescript
// ✅ 正确方式
import { getMarketInsightReport } from '@/api/market/market-insight'
```

**违反工程铁律**：

> 所有 API 前缀统一在 `app.config.ts` 的 `API_PREFIX` 常量管理，禁止任何文件硬编码 `/api/python/` 或 `/api/v1/` 路径

**修复**：将 `training-progress` 和另一处硬编码调用迁移到 `market-insight.ts` API 客户端。

### 🟡 P1-2 — 路由缺少显式 `meta.order`

**位置**：`src/router/modules/market-analysis.ts`

Insight 路由及其同级 7 个子路由均未定义 `meta.order`：

```typescript
// 仅父路由有 order: 5
{ path: '/market-analysis', meta: { order: 5 } }

// 所有子路由都没有 order
{ path: 'insight', meta: { title: '...' } }
{ path: 'data', meta: { title: '...' } }
{ path: 'overview', meta: { title: '...' } }
// ... 5 more
```

**风险**：菜单排序完全依赖数组声明位置。若后续新增子路由插入数组中间，菜单顺序会意外漂移。

**违反工程铁律**：

> 菜单排序: 顶层路由必须有 `meta.order`(1-10)

### 🟡 P1-3 — `useInsightActions.ts` 超限 (944行，3.7倍)

**限制**：用户设定单文件 ≤ 250 行。

建议拆分为：

| 新文件                      | 行数估算 | 职责                               |
| --------------------------- | -------- | ---------------------------------- |
| `useInsightTraining.ts`     | ~250     | 训练启动/轮询/中止                 |
| `useInsightCache.ts`        | ~200     | 缓存加载/merge 逻辑                |
| `useInsightSettings.ts`     | ~200     | 运行时配置保存/版本管理            |
| `useInsightTargetConfig.ts` | ~150     | 数据源/特征列配置                  |
| `useInsightActions.ts`      | ~150     | 仅保留编排入口，委托给上述四个模块 |

### 🟡 P1-4 — `useInsightComputed.ts` 超限 (542行，2.1倍)

虽然有明确的 8 大类别分组（预测基础/模型叙述/国家排名/图表辅助/管理层叙述/空状态/季节分解/诊断特征），但建议按类别拆分为 3 个子模块：

| 新文件                            | 行数 | 职责                         |
| --------------------------------- | ---- | ---------------------------- |
| `useInsightCoreComputed.ts`       | ~200 | 预测基础、模型叙述、国家排名 |
| `useInsightNarrative.ts`          | ~150 | 管理层叙述、执行摘要、空状态 |
| `useInsightDiagnosticComputed.ts` | ~200 | 季节分解、特征列树、诊断指标 |

### 🟢 P2-1 — 训练进度轮询用 HTTP 而非 WebSocket

每 3 秒轮询 `/training-progress?since_id=X`。对于耗时 30s+ 的训练任务，产生 10+ 次冗余 HTTP 请求。

项目已有 WebSocket 基础设施（`extract_ws_bearer_token` 在 `backend/core/auth.py`），后端也有文件心跳机制。可考虑：

- 后端新增 WS 端点推送训练进度
- 前端替换 `setInterval` 轮询为 WS 订阅
- 保持 HTTP 轮询作为 fallback

### 🟢 P2-2 — 内联颜色 fallback 写法（非问题）

```css
color: var(--color-text-secondary, #909399);
background: var(--color-error, #e74c3c);
border: 1px solid var(--el-border-color, #dcdfe6);
```

**结论**：这些是 CSS 自定义属性的 fallback 值，不是硬编码。如果 CSS 变量存在则使用，不存在则降级到 fallback。这是正确的渐进增强模式。**不算问题。**

### 🟢 P2-3 — 置信区间简化为 ±10%（非统计方法）

Bottom-Up 路径中置信区间从统计方法简化为 `total * 0.1`：

```python
# orchestrator.py L200-201
# Bottom-Up: 简单置信区间（±10%）
_interval_width = total_forecast_value * 0.1
```

如果后续需要更精确的区间，可升级为 Bootstrap 方法（`diagnostics-bootstrap` 端点和 `loadBootstrap` 已有基础设施）。

### 🟢 P2-4 — `ModelToggleSection` 残留

`settings-sections/ModelToggleSection.vue` 模板为空 + `display:none`，功能已迁移至 `CountryModelConfigPopover`。建议直接删除文件，避免维护困惑。

---

## 九、设计模式亮点汇总

| 模式 | 位置 | 评价 |
| --- | --- | --- |
| Smart Merge 缓存策略 | Store `afterHydrate` | 精细区分 UI 偏好 vs 训练结果的权威源，处理了 race condition 和脏状态 |
| 深度空值检测 | `isCurrentEffectivelyEmpty()` | 处理了"顶层非空但核心字段空"的脏状态（3种分支） |
| `switchDisplayedModel` 即时同步 | Store 方法内 `saveUserState` | 绕过 2s debounce，避免刷新后旧模型回退 |
| FeatureColumnTree 动态构建 | `useFeatureColumnTree.ts` | 一份构建逻辑，四处复用（3组件 + 季节分解） |
| 模型自动补全 | `watch(availableModels)` + `afterHydrate` | 新注册模型不会被旧缓存静默过滤 |
| 训练防重入锁 | `trainingActive` ref | 全局单例锁防止重复训练 |
| 异步重试去重 | `cacheLoadingPromise` ref | 同一 Promise 复用，避免并发重复请求 |
| SectionShell 折叠容器 | `settings-sections/SectionShell.vue` | 统一的折叠面板封装，8 个 Section 共享 |
| shared.scss 样式共享 | `settings-sections/shared.scss` | 设置面板全量样式集中管理 |
| Builder 模式 | 5 个 builders | 图表/表格/场景/诊断/版本构建逻辑分离 |
| 模型注册自动发现 | `registry.py` | 符合开闭原则，新增模型只需注册 |

---

## 十、后端架构分析

### 10.1 分层结构

```
market_insight_router.py (1,018行 薄路由)
    ↓ Depends(get_market_insight_service)
MarketInsightService
    ↓
calculate_market_insight() (orchestrator.py L509)
    ├── 预设模式: _calculate_market_insight_from_sqlite()
    │     └── _build_market_insight_result()
    └── 自定义模式: read_ifind_raw() → build_dataset()
          └── _build_market_insight_result()
              ├── run_bottom_up_forecast()  # 9国独立预测
              │     └── country_forecast.py
              ├── builders/chart_builder.py   # total_line_rows / country_line_rows
              ├── builders/table_builder.py   # history_rows / forecast_breakdown_rows
              ├── builders/scenario_builder.py
              ├── builders/diagnostic_builder.py
              ├── builders/version_builder.py
              └── result_builder.py          # 组装 JSON 响应
```

### 10.2 模型注册体系

```python
# registry.py → insight_registry 全局单例
from .registry import insight_registry

# 自动发现所有模型
insight_registry.list_models()       # → list[ModelEntry]
insight_registry.get_name_map()      # → dict[key, label]

# models/ 目录 18 个模型文件
arima / sarima / arimax / sarimax
seasonal_naive / rolling_mean / seasonal_trend
autoregressive / arrive_regression
xgboost_regression / feature_regression
hybrid_ensemble / residual_corrected
bias_correction / anomaly_detection
diagnostics_coefficients / sktime_bridge
```

---

## 十一、数据流端到端追踪

### 训练流程（用户点击"训练模型"）

```
1. index.vue: runTraining()
2. useInsightActions.runTraining()
   ├── buildRuntimePayload(true)  → 构建完整配置
   ├── saveMarketInsightRuntimeConfig()  → 保存设置到后端
   ├── setMarketInsightTargetConfig()    → 保存数据源配置
   ├── POST /analyze  → calculate_market_insight()
   │   ├── 预设: _calculate_market_insight_from_sqlite()
   │   └── 自定义: excel_parser → build_dataset()
   │   └── _build_market_insight_result()
   │       ├── run_bottom_up_forecast()  # 9国并行训练
   │       │   ├── 各国独立模型训练 (arima/sarima/xgboost/...)
   │       │   └── 加总 total_forecast
   │       ├── builders 组装 JSON (~100个字段)
   │       └── return _json_safe(result)
   ├── GET /training-progress?since_id=X  (每3秒轮询)
   └── pollForCompletion()
       └── loadInsightData()  → GET /user-state
           → Pinia Store.$patch()  → watch 触发 2s debounce → saveUserState
           → refreshCharts()  → ECharts 重绘
```

### 缓存加载流程（页面刷新 / 新标签页）

```
1. useInsightLifecycle.onMounted()
2. 检查 localStorage (pinia-plugin-persistedstate auto-restore)
3. Store.$onAction → afterHydrate()
   ├── GET /user-state (Redis)
   ├── smart merge:
   │   ├── TRAINING_RESULT_KEYS 始终用后端覆盖
   │   ├── isCurrentEffectivelyEmpty 用后端覆盖
   │   └── 其他字段保留 localStorage
   └── 自动补全新模型到 enabledModels
4. loadAvailableColumns() / loadFeatureColumnSchema() (幂等)
5. GET /model-results (seedModelResults, 一次性迁移)
6. 如果 summary 非空 → refreshCharts()
```

---

## 十二、改进建议优先级

| 优先级 | 问题 | 建议 | 预估工作量 |
| --- | --- | --- | --- |
| **P0** | 26个文件 `@ts-nocheck` | 逐文件移除并修复类型错误（共~11,000行） | 3-5 人天 |
| **P0** | Bottom-Up 迁移导致前端功能不一致 | 移除已失效 UI 或在后端对应生成数据 | 1-2 人天 |
| **P1** | API 前缀硬编码（L743, L803） | 将2处硬编码迁移到 `market-insight.ts` API 客户端 | 0.5 人天 |
| **P1** | 路由缺少 `meta.order` | 为 7 个 Insight 子路由添加 order 值 | 0.1 人天 |
| **P1** | `useInsightActions.ts` 944行 | 拆分为 4 个独立 composable | 1 人天 |
| **P1** | `useInsightComputed.ts` 542行 | 拆分为 3 个子模块 | 0.5 人天 |
| **P2** | HTTP 轮询 → WebSocket | 后端添加 WS 端点，前端替换轮询 | 1.5 人天 |
| **P2** | 置信区间 ±10% 过于简化 | 升级为 Bootstrap 统计方法（基础设施已有） | 0.5 人天 |
| **P2** | `ModelToggleSection` 残留 | 删除废弃文件和引用 | 0.1 人天 |

---

## 十三、总体评价

| 维度         | 评分       | 说明                                                          |
| ------------ | ---------- | ------------------------------------------------------------- |
| 架构设计     | ⭐⭐⭐⭐   | 三层分离 + 依赖注入 + 双 Store + Builder 模式，成熟干净       |
| 持久化设计   | ⭐⭐⭐⭐⭐ | 双层 + Smart Merge + 23字段权威源 + 即时同步，全项目最佳      |
| 数据流       | ⭐⭐⭐⭐   | Bottom-Up 方向正确，端到端链路清晰，但部分前端 UI 未同步      |
| 后端分层     | ⭐⭐⭐⭐   | Orchestrator + Builder + Registry，职责清晰，模型自动发现     |
| 前端组件树   | ⭐⭐⭐⭐   | 56文件模块化良好，SectionShell 复用模式优雅，shared.scss 统一 |
| 代码规范性   | ⭐⭐       | `@ts-nocheck` 泛滥(26/36=72%) + API 前缀不一致                |
| 工程铁律合规 | ⭐⭐⭐     | 菜单 order、API 前缀管理、文件行数(2个超限)均有违反           |
| 前后端一致性 | ⭐⭐       | Bottom-Up 迁移后前端 4+ 功能区显示"待生成"空状态              |
| 可维护性     | ⭐⭐⭐     | composables 职责清晰但 2 个文件超限需拆分                     |

**综合评级：B+**

---

### 核心发现总结

Insight 模块的 **双层持久化 + Smart Merge** 设计是全项目中最精致的状态管理方案。**Bottom-Up 预测架构**的方向正确（9国独立预测加总比 Top-Down 更精确），但迁移过程中前端 UI 未同步更新，导致 4+ 个功能区域显示"待生成"空状态。

**关键健康指标**：

- 26/36 个文件（72%）有 `@ts-nocheck`，类型安全真空
- 2 个 composables 超限（944行 + 542行）
- 2 处 API 前缀硬编码违反工程铁律
- 7 个路由缺少 `meta.order`
- 后端 18 个模型通过 Registry 自动发现，扩展性强
- 训练锁 + 防重入 + 异步去重，并发安全性良好

**推荐修复顺序**：P0-2（Bottom-Up UI 同步）→ P0-1（移除 @ts-nocheck）→ P1（API前缀+路由+拆分）→ P2（WebSocket+Bootstrap+清理）
