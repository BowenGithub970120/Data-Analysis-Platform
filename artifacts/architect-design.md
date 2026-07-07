# 量化分析平台升级 — 架构设计 + 任务分解

> 日期: 2026-07-06 | 版本: v1.0

## 一、现状确认

路由已 v2 升级完成（已有 data-center/strategy-template/paper-trade/performance/strategy-workbench 路由），但：
- performance/index.vue (362行) — 硬编码占位数据，未接后端
- data-center/index.vue (251行) — 有页面框架但数据源为Mock
- strategy-workbench/index.vue (291行) — 纯占位页
- 策略状态机 DDD 已实现但前端未用
- dashboard 路由未创建

## 二、任务分解（按优先级+依赖）

### 依赖关系
```
T01 (暴露已有端点) ──┬── T02 (Dashboard) ──── 需要 /api/v1/quant/dashboard/overview
                    ├── T03 (绩效分析) ────── 依赖 comparison/factor API
                    ├── T04 (交易管理) ────── 依赖 paper_trade/exchange API
                    ├── T05 (策略状态机) ──── 需要 /api/v1/strategy/{id}/promote
                    └── T06 (数据中心) ────── 需要真实数据源对接

T02-T06 完成后 → T07 (共享组件提取) → T08 (路由微调)
```

### T01: 暴露已有后端端点 [ROI最高，零后端开发]

修改现有页面，暴露已就绪的后端能力：

| 子任务 | 修改文件 | 暴露端点 | 改动 |
|--------|---------|---------|------|
| T01.1 回测对比入口 | backtest-hub/index.vue | comparison_router 10端点 | 回测结果区域加"加入对比"按钮，跳转绩效分析 |
| T01.2 超参优化入口 | backtest-hub/index.vue | /optimize + /optimize-stream | 优化Tab已有(OptimizationPanel)，检查是否调用真实端点 |
| T01.3 批量回测入口 | backtest-hub/index.vue | /batch-run | 回测TopBar加批量入口 |
| T01.4 流式回测状态 | backtest-hub 相关 composable | /run-stream (SSE) | 检查SSE流式是否已接 |
| T01.5 因子归因入口 | 绩效分析 (T03实现) | /factor/attribution | 归因Tab接真实API |
| T01.6 因子批量扫描 | factor相关页面 | /factor/batch-scan | 因子研究加批量扫描按钮 |
| T01.7 通知测试 | monitor/index.vue | /notification/test/{id} | 告警规则加测试发送按钮 |

### T02: 量化总览 Dashboard [新增 7前端文件 + 1后端端点]

```
src/views/quant-analysis/dashboard/
├── index.vue                    🆕 ≤150行  布局+数据分发
├── components/
│   ├── StrategyStatusGrid.vue   🆕 ≤120行  活跃策略卡片网格
│   ├── PnLMiniChart.vue         🆕 ≤80行   资金曲线迷你图
│   ├── RiskExposurePie.vue      🆕 ≤80行   风险敞口饼图
│   ├── AlertFeed.vue            🆕 ≤100行  最近告警列表
│   └── QuickActions.vue         🆕 ≤60行   快捷操作栏
├── composables/
│   └── useDashboard.ts          🆕 ≤150行  聚合查询逻辑
├── styles/
│   └── _dashboard.scss          🆕 ≤80行   Dashboard专用样式
└── types.ts                     🆕 ≤40行
```

后端新增: `GET /api/v1/quant/dashboard/overview` 聚合端点

### T03: 绩效分析页面 [改造 10文件，0后端]

改造 performance/ 目录，从硬编码占位数据改为真实API对接：

```
src/views/quant-analysis/performance/
├── index.vue                         ✏️ 保持 ≤200行  3Tab切换
├── components/
│   ├── ComparisonPanel.vue           ✏️ 对接 comparisonApi
│   ├── ComparisonTable.vue           🆕 ≤100行  对比表格
│   ├── EquityCurveOverlay.vue        🆕 ≤80行   资金曲线叠加图
│   ├── FactorPerformancePanel.vue    ✏️ 对接 factorApi
│   ├── FactorICTrend.vue             🆕 ≤80行   IC时序图
│   ├── AttributionPanel.vue          ✏️ 对接因子归因API
│   ├── AttributionChart.vue          🆕 ≤80行   归因柱状图
│   └── AttributionTable.vue          🆕 ≤80行   归因表格
├── composables/
│   ├── useComparison.ts              ✏️ ≤150行  对比逻辑
│   ├── useFactorPerformance.ts       ✏️ ≤120行  因子表现
│   └── useAttribution.ts             🆕 ≤100行  归因逻辑
├── styles/
│   └── _performance.scss             ✏️ ≤60行
└── types.ts                          ✏️ ≤50行
```

### T04: 交易管理页面 [新增 8文件，0后端]

新建 trading-hub/ 合并模拟+实盘：

```
src/views/quant-analysis/trading-hub/
├── index.vue                         🆕 ≤150行  Tab切换+权限控制
├── components/
│   ├── AccountPanel.vue              🆕 ≤150行  账户管理(模拟+实盘共用)
│   ├── OrderPanel.vue                🆕 ≤150行  下单面板
│   ├── PositionPanel.vue             🆕 ≤120行  持仓面板
│   ├── RiskPanel.vue                 🆕 ≤120行  风控面板
│   └── TradeHistoryTable.vue         🆕 ≤100行  交易历史
├── composables/
│   ├── useTradingAccount.ts          🆕 ≤150行  账户逻辑
│   ├── useTradingOrder.ts            🆕 ≤150行  下单逻辑
│   └── useTradingPosition.ts         🆕 ≤100行  持仓逻辑
├── styles/
│   └── _trading.scss                 🆕 ≤80行
└── types.ts                          🆕 ≤50行
```

路由调整: live-trading isHide:true, paper-trade isHide:true, 新增 trading-hub 可见

### T05: 策略状态机前端接入 [3文件 + 1后端端点]

```
src/views/quant-analysis/strategy/
├── components/
│   └── StrategyStatusBadge.vue       🆕 ≤80行  状态徽章组件
├── composables/
│   └── useStrategyLifecycle.ts       🆕 ≤150行 状态机逻辑
├── index.vue                         ✏️ 加状态徽章+promote按钮
```

后端新增: `POST /api/v1/strategy/{strategy_id}/promote` 触发状态转换

### T06: 数据中心改造 [改造 5-7文件]

```
src/views/quant-analysis/data-center/
├── index.vue                         ✏️ ≤150行
├── components/
│   ├── DataSourcePanel.vue           ✏️ 对接真实数据源
│   ├── DataSourceCard.vue            ✏️ 状态灯+详情
│   ├── DataPreviewPanel.vue          ✏️ 对接真实数据
│   ├── DataQualityPanel.vue          ✏️ 对接质量检查
│   ├── QualityScoreGauge.vue         🆕 ≤80行  质量评分仪表
│   └── QualityDetailTable.vue        🆕 ≤100行 质量详情表格
├── composables/
│   └── useDataSourceConfig.ts        ✏️ ≤150行 真实数据源对接
├── styles/
│   └── _data-center.scss             🆕 ≤80行
└── types.ts                          ✏️ ≤50行
```

后端: data_center_router 5端点从Mock改为真实实现

### T07: 共享组件 [6个新文件]

```
src/views/quant-analysis/components/shared/
├── StatCard.vue         🆕 ≤80行   统计卡片(数字+标签+趋势)
├── EmptyState.vue       🆕 ≤60行   空状态占位(已有QuantEmptyState?检查)
├── StatusBadge.vue      🆕 ≤60行   状态徽章(颜色+文字)
├── MetricTable.vue      🆕 ≤120行  指标表格(可排序)
├── ChartContainer.vue   🆕 ≤80行   图表容器(标题+工具栏+canvas)
└── TabContainer.vue     🆕 ≤80行   Tab容器(懒加载+keep-alive)
```

### T08: 路由配置微调

- 新增 dashboard 路由 (group: null, order: -1, 在量化总览位置)
- trading-hub 路由 (替代 live-trading + paper-trade)
- live-trading → isHide: true
- paper-trade → isHide: true
- i18n 补充: dashboard, tradingHub

## 三、文件清单汇总

| 任务 | 新增文件 | 修改文件 | 后端改动 |
|------|:------:|:------:|:------:|
| T01 | 0 | 4-6 | 0 |
| T02 | 8 | 0 | 1端点 |
| T03 | 4 | 6 | 0 |
| T04 | 9 | 1(路由) | 0 |
| T05 | 2 | 1 | 1端点 |
| T06 | 2 | 5 | 1完善 |
| T07 | 6 | 0 | 0 |
| T08 | 0 | 1 | 0 |
| **合计** | **31** | **~20** | **2端点+1完善** |

## 四、执行顺序

```
T01 → T02 → T03 → T04 → T05 → T06 → T07 → T08
       └───── 可并行 ─────┘
```

T01 是基础（确认已有端点可调用），T02-T06 可部分并行（不同模块独立），T07 需等前面完成（才知道哪些可提取为共享组件），T08 最后统一调整路由。

## 五、执行策略

采用**快速模式**（每个模块 ≤ 10 文件，纯前端改动为主），由工程师逐个任务执行。每个任务完成后立即验证（检查 lint/typecheck），确认无问题后继续下一个。

## 六、架构约束（重申）

1. .vue ≤ 200行 / .ts ≤ 250行
2. 组件只做展示，逻辑在 composable
3. 每个模块: index.vue + components/ + composables/ + types.ts
4. 样式用 DESIGN.md 令牌 (var(--art-*), var(--text-*))
5. API 路径统一 API_PREFIX 常量
6. 涨跌色: var(--art-error) 红涨 / var(--art-success) 绿跌
