# /quant-analysis 优化方案规划书

> 版本：v1.0 | 日期：2026-06-06 | 对标：综合评分 6.8 → 目标 8.5
> 总工期预估：6~8 周（3 人并行，不含 P3）

---

## 一、顶层设计原则

### 1.1 优化哲学

**不重建、不重构、不重写。** 现有代码的架构（三层后端 + Composable 前端 + Store 事件总线）是正确的，优化是在此基础上的精准修补。

### 1.2 三项核心策略

| 策略 | 说明 | 解决的评分维度 |
|------|------|---------------|
| **串联** | 打通 4 个断链点，让数据在页面间自动流转 | 功能协同性 5.5→8.0 |
| **精简** | 消除 3 处冗余设计，合并/降级/移除无价值页面 | 模块划分 6.5→8.0 |
| **引导** | 建立首次使用引导+跨页面工作区，降低认知负担 | 操作路径 5.0→7.5 |

### 1.3 技术原则

- **不修改现有页面内部逻辑**——只通过新增 composable、store action、路由参数来桥接
- **事件总线（QuantEventBus）优先**——避免跨页面直接 import，维持现有解耦模式
- **后端不动**——当前后端能力充足，所有优化只改前端（除非特别标注）
- **渐进式上线**——每个 P0 项独立可测，不阻塞其他项

---

## 二、优化路线图

```
Week 1-2 (P0)     Week 3-4 (P1)      Week 5-6 (P2)      Week 7-8 (P3)
┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ ① 风控验证   │  │ ⑤ 上线引导   │  │ ⑨ 回测对比   │  │ ⑭ 因子收藏   │
│ ② 策略→回测  │  │ ⑥ 环境联动   │  │ ⑩ keepAlive  │  │ ⑮ 工作区     │
│ ③ 因子→策略  │  │ ⑦ 实验/工作流 │  │ ⑪ 参数模板   │  │ ⑯ 风控统一   │
│ ④ paper-trade│  │ ⑧ onboarding │  │ ⑫ SSE完善    │  │ ⑰ 熔断器入口 │
│              │  │              │  │ ⑬ 版本diff   │  │ ⑱ 资产枚举   │
│              │  │              │  │              │  │ ⑲ 批量操作   │
└──────────────┘  └──────────────┘  └──────────────┘  └──────────────┘
```

---

## 三、详细实施方案

### 第一阶段：P0 — 打通断链 + 清除冗余（2周）

#### P0-1：风控参数端到端验证（0.5天）⭐ 最高优先级

**现状**：`useGatewayTrading.ts` 的 `loadRiskParams`/`updateRiskParams` 函数体已修复（2026-06-06），但尚未在运行环境中验证。

**实施步骤**：
1. **后端验证**：确认 `GET /api/v1/gateway/{key}/risk-params` 和 `POST /api/v1/gateway/{key}/risk-params` 响应正常
2. **前端验证**：在 live-trading 页面打开风控 Tab，确认点击"加载风控参数"能获取到数据
3. **清理降级代码**：删除 `live-trading/index.vue` 第 970 行附近的降级注释
4. **统一错误提示**：将可选链调用 `trading.loadRiskParams?.()` 改为直接调用 `trading.loadRiskParams()`（已确认函数存在）

**涉及文件**：
```
src/views/quant-analysis/live-trading/index.vue  — 清理降级注释，去掉可选链
src/views/quant-analysis/gateway/composables/useGatewayTrading.ts  — 已修复，无需改
backend/routers/gateway/gateway_router.py  — 已添加，无需改
```

**验收标准**：打开 live-trading → 风控 Tab → 显示当前风控参数值 → 修改并保存 → 刷新后值保留

---

#### P0-2：策略研究 → 回测验证 参数传递（1.5天）

**现状**：用户写完策略后，需要手动切到 backtest-hub，重新选择标的、设置参数、输入策略代码。

**方案**：在 strategy 页面增加"发送到回测中心"按钮，通过 **路由参数 + Store** 传递策略 ID 和参数。

**实施步骤**：

1. **扩展 QuantEventBus**——新增事件类型 `strategySentToBacktest`

```typescript
// src/store/modules/quant-event-bus.ts
export type QuantEventMap = {
  // ... existing events
  strategySentToBacktest: {
    strategyId: string
    strategyName: string
    parameters?: Record<string, unknown>
  }
}
```

2. **StrategyOverviewCard 增加"一键回测"按钮**

```vue
<!-- src/views/quant-analysis/strategy/index.vue 中新增 -->
<el-button type="primary" size="small" @click="sendToBacktest">
  一键回测
</el-button>
```

3. **Strategy 页面增加 sendToBacktest 逻辑**

```typescript
// src/views/quant-analysis/strategy/index.vue script 中
function sendToBacktest() {
  if (!currentStrategy.value) return
  // 广播事件
  quantEventBus.emit('strategySentToBacktest', {
    strategyId: currentStrategy.value.id,
    strategyName: currentStrategy.value.name,
    parameters: currentStrategy.value.parameters,
  })
  // 导航到 backtest-hub
  router.push({
    path: '/quant-analysis/backtest',
    query: { fromStrategy: currentStrategy.value.id }
  })
}
```

4. **Backtest-hub 页面监听事件并自动加载策略**

```typescript
// src/views/quant-analysis/backtest-hub/index.vue onMounted 中
onMounted(() => {
  // 检查路由参数
  const fromStrategy = route.query.fromStrategy as string | undefined
  if (fromStrategy) {
    loadStrategyFromId(fromStrategy)
  }

  // 监听事件
  quantEventBus.on('strategySentToBacktest', (payload) => {
    loadStrategyFromId(payload.strategyId, payload.parameters)
  })
})
```

**涉及文件**：
```
src/store/modules/quant-event-bus.ts           — 新增事件类型
src/views/quant-analysis/strategy/index.vue    — 新增按钮 + sendToBacktest 函数
src/views/quant-analysis/backtest-hub/index.vue — 新增监听 + loadStrategyFromId
```

**验收标准**：策略页面点击"一键回测"→ 自动跳转到 backtest-hub → 策略代码和参数自动填充 → 用户只需点击"开始回测"

---

#### P0-3：因子分析 → 策略研究 数据传递（1.5天）

**现状**：用户在因子分析页面筛选出有效因子后，需要手动切换到策略页面重新输入因子表达式。

**方案**：在 factor 页面的"策略模板"模式（`StrategyTemplatePanel`）中增加"生成策略草稿"功能。

**实施步骤**：

1. **新增事件 `factorToStrategy`**

```typescript
// src/store/modules/quant-event-bus.ts
export type QuantEventMap = {
  // ... existing events
  factorToStrategy: {
    factorName: string
    factorExpression: string
    factorParams?: Record<string, unknown>
  }
}
```

2. **改造 StrategyTemplatePanel**——目前已有"策略模板"模式，需要对接策略创建 API

```typescript
// src/views/quant-analysis/factor/panels/StrategyTemplatePanel.vue
// 或对应 composable
async function createStrategyFromFactor() {
  const factorData = extractCurrentFactor()
  // 创建策略草稿
  const strategyId = await strategyApi.create({
    name: `基于${factorData.factorName}的策略`,
    code: generateStrategyCode(factorData),
    tags: ['from-factor'],
    source: 'factor-template',
  })
  // 通知策略页面
  quantEventBus.emit('factorToStrategy', {
    factorName: factorData.factorName,
    factorExpression: factorData.expression,
  })
  // 导航到策略页面
  router.push({
    path: '/quant-analysis/strategy',
    query: { fromFactor: strategyId }
  })
}
```

3. **Factor 页面其他模式（single/crossSection 等）增加"导出到策略"按钮**

在因子详情面板的工具栏中增加统一操作入口。

**涉及文件**：
```
src/store/modules/quant-event-bus.ts           — 新增事件类型
src/views/quant-analysis/factor/panels/StrategyTemplatePanel.vue — 对接 API + 事件广播
src/views/quant-analysis/factor/composables/  — 各模式面板增加导出按钮
src/views/quant-analysis/strategy/index.vue   — 监听事件，自动填充
```

**验收标准**：因子分析页面 → 筛选有效因子 → 点击"生成策略" → 自动创建策略草稿 → 跳转到策略页面 → 代码已预填因子表达式

---

#### P0-4：Paper-trade 模块重构（3天）

**现状**：整个页面标注 MOCK，作为独立菜单项存在但没有实际价值。

**方案**：选择方案 B（合并到 backtest-hub 作为"前向测试"Tab），原因：
- 方案 A（对接真实模拟后端）需要后端新开发，周期长
- 方案 B 只需前端改动，3 天可完成
- 方案 B 更符合用户心智模型——前向测试是回测的自然延伸

**实施步骤**：

1. **backtest-hub 新增 Tab：`forward`（前向测试）**

```vue
<!-- src/views/quant-analysis/backtest-hub/index.vue -->
<template #forward>
  <ForwardTestPanel
    :strategy-id="currentStrategyId"
    :params="backtestParams"
    @send-to-paper="handleSendToPaper"
  />
</template>
```

2. **创建 ForwardTestPanel 组件**——复用 paper-trade 的核心逻辑（usePaperTrade composable），去掉 MOCK 标识

```vue
<!-- src/views/quant-analysis/backtest-hub/components/ForwardTestPanel.vue -->
<script setup lang="ts">
// 复用 paper-trade 的 composable
const { submitOrder, positions, orders, account } = usePaperTrade({
  initialCapital: computed(() => props.params.initialCapital),
  strategyCode: computed(() => props.strategyCode),
})
</script>
```

3. **菜单结构调整**——从 quant-analysis 路由中移除 paper-trade 页面

```typescript
// src/router/modules/quant-analysis.ts
// 删除 paper-trade 路由配置
// trading 分组从 3 个页面变为 2 个：live-trading / monitor
```

4. **迁移 paper-trade 已有功能**——将 paper-trade 中可用的功能（下单面板、持仓列表、订单记录）移到 ForwardTestPanel

**涉及文件**：
```
src/views/quant-analysis/backtest-hub/index.vue              — 新增 forward Tab
src/views/quant-analysis/backtest-hub/components/ForwardTestPanel.vue  — 新组件
src/views/quant-analysis/paper-trade/index.vue               — 保留作引用，后续可删除
src/router/modules/quant-analysis.ts                         — 移除 paper-trade 路由
```

**验收标准**：
- 菜单中不再显示"模拟交易"入口
- backtest-hub 新增"前向测试"Tab，用户回测后可直接进入前向测试
- 前向测试使用当前策略和参数，无需重新配置

---

### 第二阶段：P1 — 提升核心体验（2周）

#### P1-1：回测结果 → 实盘交易 上线引导（2天）

**现状**：回测结果即使满足成熟度条件（Sharpe>1.0/回撤<20%/胜率>40%），用户也无法从回测结果直接发起上线流程。

**方案**：回测结果面板增加"推送到实盘候选"按钮，触发上线引导流程。

**实施步骤**：

1. **回测概览 Tab 增加上线条件检查**

```typescript
// src/views/quant-analysis/backtest-hub/composables/useBacktestMetrics.ts
const isEligibleForLive = computed(() => {
  if (!metrics.value) return false
  return (
    metrics.value.sharpe > 1.0 &&
    metrics.value.maxDrawdown < 0.2 &&
    metrics.value.winRate > 0.4
  )
})
```

2. **概览面板增加"推送到实盘候选"按钮**

```vue
<!-- src/views/quant-analysis/backtest-hub/components/BacktestOverview.vue -->
<el-alert
  v-if="isEligibleForLive"
  title="策略已达到实盘准入条件"
  type="success"
  :description="`夏普${metrics.sharpe.toFixed(2)} | 回撤${(metrics.maxDrawdown * 100).toFixed(1)}% | 胜率${(metrics.winRate * 100).toFixed(0)}%`"
  show-icon
>
  <template #action>
    <el-button type="primary" size="small" @click="pushToLiveCandidates">
      推送到实盘候选
    </el-button>
  </template>
</el-alert>
```

3. **实盘候选列表对接 live-trading**

```typescript
// 通过事件总线通知 live-trading 页面
quantEventBus.emit('liveCandidateAdded', {
  strategyId: strategyId,
  strategyName: strategyName,
  metrics: metrics.value,
  backtestId: backtestId,
})
```

4. **Live-trading 页面增加"候选策略"选择器**

用户连接 Gateway 时，可从候选策略列表中选择，自动通过成熟度校验。

**涉及文件**：
```
src/views/quant-analysis/backtest-hub/composables/useBacktestMetrics.ts  — 新增计算属性
src/views/quant-analysis/backtest-hub/components/BacktestOverview.vue    — 新增按钮+alert
src/store/modules/quant-event-bus.ts                                      — 新增事件
src/views/quant-analysis/live-trading/index.vue                          — 新增候选策略选择器
```

**验收标准**：回测结果满足条件 → 显示绿色 alert → 点击"推送到实盘候选" → live-trading 中显示该策略 → 连接 Gateway 时自动校验

---

#### P1-2：市场环境 → 策略选择 联动（1.5天）

**现状**：市场环境识别页面是信息孤岛，输出结果不被其他页面使用。

**方案**：市场环境标签注入到 Store，策略研究和回测中心根据环境自动过滤/推荐策略。

**实施步骤**：

1. **Store 增加环境状态**

```typescript
// src/store/modules/quant-shared.ts
export const useQuantSharedStore = defineStore('quantShared', () => {
  const currentRegime = ref<RegimeInfo | null>(null)
  const setCurrentRegime = (regime: RegimeInfo) => {
    currentRegime.value = regime
  }
  return { currentRegime, setCurrentRegime }
})
```

2. **market-regime 页面更新 Store**

```typescript
// src/views/quant-analysis/market-regime/index.vue
watch(currentRegimeResult, (newVal) => {
  if (newVal) {
    quantSharedStore.setCurrentRegime(newVal)
  }
})
```

3. **策略研究页面增加环境标签筛选**

```vue
<!-- src/views/quant-analysis/strategy/index.vue 中策略列表筛选 -->
<el-tag
  v-if="quantSharedStore.currentRegime"
  type="info"
  closable
  @close="clearRegimeFilter"
>
  当前环境：{{ quantSharedStore.currentRegime.label }}
</el-tag>
```

4. **回测中心增加环境推荐**

在回测配置面板中，根据当前环境推荐初始参数。

**涉及文件**：
```
src/store/modules/quant-shared.ts              — 新增 currentRegime 状态
src/views/quant-analysis/market-regime/index.vue — watch 写入 store
src/views/quant-analysis/strategy/index.vue    — 新增环境筛选
src/views/quant-analysis/backtest-hub/index.vue — 新增环境推荐
```

**验收标准**：打开市场环境页面 → 识别结果自动写入 Store → 切换到策略页面 → 看到"当前环境"标签 → 策略列表按环境过滤

---

#### P1-3：实验管道与工作流编辑器 功能明确（3天）

**现状**：两者功能重叠，用户不清楚该用哪个。

**方案**：重新定义分工，消除重叠。

**实施步骤**：

1. **明确分工定位**

| | 工作流编辑器 | 实验管道 |
|---|---|---|
| 定位 | 单策略流程编排 | 多策略批量实验 |
| 输入 | 1 个策略 + 1 套参数 | N 个策略 + M 套参数网格 |
| 输出 | 1 个回测结果 | 1 张对比排名表 |
| 典型用户 | 研究员打磨单个策略 | 研究员批量筛选策略 |

2. **工作流编辑器移除批量参数组合功能**

从 VueFlow 节点面板中移除参数网格节点，专注于流程编排。

3. **实验管道增强批量对比能力**

- 实验列表增加"批量运行"按钮
- 实验结果增加帕累托前沿可视化
- 增加"导出排名"功能

**涉及文件**：
```
src/views/quant-analysis/workflow/index.vue    — 移除参数网格节点
src/views/quant-analysis/experiment/index.vue  — 增强批量对比 UI
src/views/quant-analysis/experiment/composables/useExperimentList.ts — 新增批量运行
```

**验收标准**：用户明确理解两个功能的区别——工作流用于编排，实验用于批量对比

---

#### P1-4：告警与通知页面职责拆分（2天）

**现状**：一个页面混杂了告警规则、通知渠道、信号日志、熔断器、实时指标 5 个关注点。

**方案**：拆分为"告警监控"和"系统状态"两个 Tab 组。

**实施步骤**：

1. **重新组织 Tab 结构**

```
告警监控组：规则 / 历史 / 信号日志
系统状态组：实时指标 / 熔断器
```

2. **增加 Tab 分组视觉分隔**

```vue
<el-tabs>
  <el-tab-pane label="告警监控">
    <el-tabs type="border-card">
      <el-tab-pane label="规则">...</el-tab-pane>
      <el-tab-pane label="历史">...</el-tab-pane>
      <el-tab-pane label="信号日志">...</el-tab-pane>
    </el-tabs>
  </el-tab-pane>
  <el-tab-pane label="系统状态">
    <el-tabs type="border-card">
      <el-tab-pane label="实时指标">...</el-tab-pane>
      <el-tab-pane label="熔断器">...</el-tab-pane>
    </el-tabs>
  </el-tab-pane>
</el-tabs>
```

3. **更新导航菜单名称**——改为"告警监控"

**涉及文件**：
```
src/views/quant-analysis/monitor/index.vue     — 重构 Tab 结构
src/router/modules/quant-analysis.ts           — 更新菜单名称
```

**验收标准**：监控页面显示两个 Tab 分组 → 用户能直观理解分组逻辑

---

#### P1-5：首次使用引导流程（2天）

**现状**：用户打开量化分析菜单，面对 9 个入口，无从下手。

**方案**：增加角色选择 + 工作流推荐引导。

**实施步骤**：

1. **创建 OnboardingGuide 组件**

```vue
<!-- src/views/quant-analysis/components/OnboardingGuide.vue -->
<template>
  <el-dialog v-model="visible" title="欢迎使用量化分析" width="600px">
    <p>请选择您的角色，我们将为您推荐起始工作流：</p>
    <el-radio-group v-model="selectedRole">
      <el-radio value="researcher">研究员 - 从因子研究开始</el-radio>
      <el-radio value="trader">交易员 - 从策略编写开始</el-radio>
    </el-radio-group>
    <template #footer>
      <el-button @click="start(selectedRole)">开始引导</el-button>
    </template>
  </el-dialog>
</template>
```

2. **根据角色推荐起始页面**

- 研究员：因子分析 → 策略编写 → 回测验证 → 工作流
- 交易员：策略编写 → 回测验证 → 模拟交易 → 实盘交易

3. **首次访问检测**

在 `src/views/quant-analysis/index/index.vue`（父路由组件）中检测 localStorage 标记，首次访问时弹出引导。

**涉及文件**：
```
src/views/quant-analysis/components/OnboardingGuide.vue  — 新组件
src/views/quant-analysis/index/index.vue                  — 引导触发逻辑
```

**验收标准**：首次打开量化分析 → 弹出角色选择 → 选择后推荐起始页面 → 可跳过

---

### 第三阶段：P2 — 提升专业度（2周）

#### P2-1：回测对比拆为独立页面（3天）

**现状**：backtest-hub 单页 1509 行，6 个 Tab 全部加载。

**方案**：将"回测对比"Tab 拆为独立页面 `/quant-analysis/backtest/comparison`。

**实施步骤**：

1. **新增路由**

```typescript
// src/router/modules/quant-analysis.ts
{
  path: 'backtest/comparison',
  name: 'QuantBacktestComparison',
  component: '/quant-analysis/backtest-hub/comparison/index',
  meta: {
    title: 'menus.quantAnalysis.backtestComparison',
    icon: 'ri-exchange-line',
    order: 4.5,
    group: 'validation',
    keepAlive: false, // 对比页面不需要常驻
    roles: ['R_SUPER', 'R_ADMIN', 'R_USER'],
  }
}
```

2. **提取 ComparisonPanel 为独立页面**

- 将 `BacktestComparisonPanel` 组件代码移出 backtest-hub
- 新建 `src/views/quant-analysis/backtest-hub/comparison/index.vue`
- 复用已有的 `comparison.ts` API

3. **backtest-hub 中 Tab 替换为链接**

```vue
<el-tab-pane label="回测对比">
  <el-empty description="回测对比已移至独立页面">
    <el-button @click="router.push('/quant-analysis/backtest/comparison')">
      前往对比页面
    </el-button>
  </el-empty>
</el-tab-pane>
```

**涉及文件**：
```
src/router/modules/quant-analysis.ts           — 新增路由
src/views/quant-analysis/backtest-hub/comparison/index.vue  — 新页面
src/views/quant-analysis/backtest-hub/index.vue            — 替换 Tab
```

**验收标准**：backtest-hub 中"回测对比"Tab 变为链接 → 点击后跳转到独立页面 → 对比功能正常

---

#### P2-2：keepAlive 优化（1天）

**现状**：9 个页面全部 keepAlive: true，backtest-hub(1509行) 和 live-trading(1187行) 常驻内存。

**方案**：对大页面启用 keepAliveExclude，设置 LRU 缓存上限。

**实施步骤**：

1. **识别高内存页面**——backtest-hub（最大）、live-trading（含 WebSocket）、factor（18 模式）
2. **对 backtest-hub 和 factor 设置 keepAliveExclude**

```typescript
// src/router/modules/quant-analysis.ts
{
  path: 'backtest',
  meta: {
    keepAlive: true,
    keepAliveExclude: true, // 利用现有 worktab.ts 的排除机制
  }
}
```

3. **检查 worktab.ts 的 LRU 实现**——确认是否支持最大缓存页面数设置

**涉及文件**：
```
src/router/modules/quant-analysis.ts  — 配置 keepAliveExclude
src/store/modules/worktab.ts          — 确认 LRU 机制
```

**验收标准**：切换 5 个页面后 → 最早的页面被自动销毁 → 内存占用稳定

---

#### P2-3：回测参数模板机制（2天）

**现状**：每次回测都需要手动输入标的、时间范围、初始资金。

**方案**：增加参数模板保存/加载功能。

**实施步骤**：

1. **创建模板存储 composable**

```typescript
// src/views/quant-analysis/backtest-hub/composables/useBacktestTemplates.ts
export function useBacktestTemplates() {
  const TEMPLATE_KEY = 'quant-backtest-templates'

  function saveTemplate(name: string, params: BacktestParams) {
    const templates = loadAllTemplates()
    templates.push({ id: generateId(), name, params, createdAt: Date.now() })
    localStorage.setItem(TEMPLATE_KEY, JSON.stringify(templates))
  }

  function loadTemplate(id: string): BacktestParams | null {
    return loadAllTemplates().find(t => t.id === id)?.params ?? null
  }

  function loadAllTemplates(): BacktestTemplate[] {
    try {
      return JSON.parse(localStorage.getItem(TEMPLATE_KEY) || '[]')
    } catch {
      return []
    }
  }

  function deleteTemplate(id: string) { ... }

  return { saveTemplate, loadTemplate, loadAllTemplates, deleteTemplate }
}
```

2. **回测配置面板增加模板选择器**

```vue
<el-select v-model="selectedTemplate" placeholder="加载参数模板" @change="applyTemplate">
  <el-option
    v-for="t in templates"
    :key="t.id"
    :label="t.name"
    :value="t.id"
  />
</el-select>
<el-button @click="showSaveDialog">保存为模板</el-button>
```

**涉及文件**：
```
src/views/quant-analysis/backtest-hub/composables/useBacktestTemplates.ts  — 新文件
src/views/quant-analysis/backtest-hub/components/BacktestConfig.vue       — 新增 UI
```

**验收标准**：配置好回测参数 → 保存为模板 → 下次打开时从模板加载 → 参数自动填充

---

#### P2-4：SSE 流式解析器增强（2天）

**现状**：手写 SSE 解析器（252 行），缺少超时重试和断点续传。

**方案**：增强 `sse-stream.ts`。

**实施步骤**：

1. **增加超时机制**

```typescript
// src/utils/sse-stream.ts
const DEFAULT_TIMEOUT_MS = 30000 // 30 秒无数据判定超时

class SSEClient {
  private timeoutTimer: ReturnType<typeof setTimeout> | null = null
  private retryCount = 0
  private maxRetries = 3

  private resetTimeout() {
    if (this.timeoutTimer) clearTimeout(this.timeoutTimer)
    this.timeoutTimer = setTimeout(() => {
      this.onError?.(new Error('SSE 连接超时'))
      this.reconnect()
    }, DEFAULT_TIMEOUT_MS)
  }

  private reconnect() {
    if (this.retryCount >= this.maxRetries) return
    this.retryCount++
    const delay = Math.min(1000 * Math.pow(2, this.retryCount), 10000)
    setTimeout(() => this.connect(), delay)
  }
}
```

2. **增加取消后清理**——确保取消时释放资源，避免内存泄漏

**涉及文件**：
```
src/utils/sse-stream.ts  — 增强超时/重试/清理逻辑
```

**验收标准**：回测执行中网络中断 → SSE 自动重试（最多 3 次）→ 重连成功后恢复进度

---

#### P2-5：策略版本 Diff 对比视图（1.5天）

**现状**：后端已有 compare 端点，但前端无 diff UI。

**方案**：利用 Monaco Editor 的 diff 模式展示版本差异。

**实施步骤**：

1. **安装/确认 Monaco Editor 可用**

```typescript
// 项目中已有 Monaco Editor 支持（策略编辑器中已使用）
```

2. **创建 DiffViewer 组件**

```vue
<!-- src/views/quant-analysis/strategy/components/VersionDiffViewer.vue -->
<template>
  <el-dialog title="版本对比" v-model="visible" width="90%">
    <div ref="diffContainer" style="height: 500px"></div>
  </el-dialog>
</template>

<script setup lang="ts">
import * as monaco from 'monaco-editor'

onMounted(async () => {
  const [originalCode, modifiedCode] = await Promise.all([
    strategyApi.getVersionCode(props.versionA.id),
    strategyApi.getVersionCode(props.versionB.id),
  ])
  monaco.editor.createDiffEditor(diffContainer.value!, {
    originalEditable: false,
    renderSideBySide: true,
  }).then(editor => {
    editor.setModel({
      original: monaco.editor.createModel(originalCode, 'python'),
      modified: monaco.editor.createModel(modifiedCode, 'python'),
    })
  })
})
</script>
```

**涉及文件**：
```
src/views/quant-analysis/strategy/components/VersionDiffViewer.vue  — 新组件
src/views/quant-analysis/strategy/index.vue                         — 集成到版本历史抽屉
```

**验收标准**：版本历史中选择两个版本 → 点击"对比" → 显示 Monaco diff 编辑器 → 增删改高亮

---

#### P2-6：统一错误处理中间件（1.5天）

**现状**：错误处理分散在 15+ 个文件中，每个 composable 各自 try-catch。

**方案**：在 `auth-fetch.ts` 层增加统一错误拦截和 UI 通知。

**实施步骤**：

1. **在 auth-fetch 中增加全局错误回调**

```typescript
// src/utils/http/auth-fetch.ts
export type GlobalErrorHandler = (error: unknown, context: { url: string; method: string }) => void

let globalErrorHandler: GlobalErrorHandler | null = null

export function setGlobalErrorHandler(handler: GlobalErrorHandler) {
  globalErrorHandler = handler
}

export async function authFetch(url: string, options?: RequestInit): Promise<Response> {
  try {
    const response = await fetch(url, options)
    if (!response.ok) {
      globalErrorHandler?.(new Error(`HTTP ${response.status}`), { url, method: options?.method || 'GET' })
    }
    return response
  } catch (error) {
    globalErrorHandler?.(error, { url, method: options?.method || 'GET' })
    throw error
  }
}
```

2. **在 App.vue 或量化分析入口注册全局处理器**

```typescript
// src/views/quant-analysis/index/index.vue
import { setGlobalErrorHandler } from '@/utils/http/auth-fetch'
import { ElNotification } from 'element-plus'

setGlobalErrorHandler((error, context) => {
  if (import.meta.env.DEV) {
    console.warn(`[Quant] ${context.method} ${context.url} failed:`, error)
  }
  // 只对非用户触发的后台请求显示通知
  if (!context.url.includes('health') && !context.url.includes('heartbeat')) {
    ElNotification({
      title: '请求异常',
      message: `${context.method} ${context.url.split('/').pop()} 失败`,
      type: 'warning',
      duration: 3000,
    })
  }
})
```

**涉及文件**：
```
src/utils/http/auth-fetch.ts                     — 增加全局错误回调机制
src/views/quant-analysis/index/index.vue         — 注册处理器
```

**验收标准**：任意 API 请求失败 → 自动显示 Notification → 不阻断用户操作

---

### 第四阶段：P3 — 体验与生态（2周）

#### P3-1：因子分析模式收藏（2天）

**现状**：18 个模式平铺展示，中级用户认知负担大。

**方案**：增加"常用模式"收藏 + 模式搜索 + 默认配置。

**实施步骤**：

1. **收藏机制**——localStorage 存储用户收藏的模式 ID
2. **模式搜索**——顶栏增加模式搜索框（filter 模式列表）
3. **默认配置**——根据角色（研究员/交易员）设置默认模式集合

**涉及文件**：
```
src/views/quant-analysis/factor/index.vue  — 增加搜索/收藏 UI
```

**验收标准**：用户可收藏 3~5 个常用模式 → 下次打开只显示收藏的模式 → 可搜索

---

#### P3-2：跨页面工作区（5天）

**现状**：用户需要在 9 个页面间频繁切换，丢失上下文。

**方案**：实现"工作区"概念——分屏模式，左侧显示因子/策略列表，右侧显示详情。

**实施步骤**：

1. **创建 WorkspaceLayout 组件**

```vue
<!-- src/views/quant-analysis/components/WorkspaceLayout.vue -->
<template>
  <div class="workspace-layout">
    <div class="workspace-sidebar" :style="{ width: sidebarWidth + 'px' }">
      <slot name="sidebar" />
    </div>
    <div class="workspace-main">
      <slot name="main" />
    </div>
  </div>
</template>
```

2. **在路由层面支持 workspace 模式**——通过 URL 参数 `?workspace=factor+strategy`

3. **实现拖拽分割**——使用 splitpanes 或 CSS resize

**涉及文件**：
```
src/views/quant-analysis/components/WorkspaceLayout.vue  — 新组件
src/views/quant-analysis/index/index.vue                  — 集成 workspace
```

**验收标准**：用户可同时查看因子结果和策略编辑器 → 左右分屏 → 可拖拽调整比例

---

#### P3-3：模拟交易风控统一（1.5天）

**现状**：paper-trade 的风控逻辑独立，与实盘不一致。

**方案**：将 paper-trade 的订单验证委托给 `AdvancedTradeAPI.validate_order()`。

**实施步骤**：

1. **后端新增模拟交易风控端点**（如 `POST /paper-trade/validate-order`）
2. **前端 paper-trade 下单前调用验证端点**

**涉及文件**：
```
backend/routers/quant/paper_trade_router.py  — 新增 validate-order 端点
src/api/quant/paper-trade.ts                  — 新增 validateOrder API
src/views/quant-analysis/paper-trade/composables/usePaperTrade.ts  — 集成验证
```

**验收标准**：paper-trade 下单 → 触发 validate_order() → 风控参数生效

---

#### P3-4：熔断器手动操作入口（1天）

**现状**：监控页面只展示熔断器状态，无法手动干预。

**方案**：增加"手动熔断/恢复"按钮。

**实施步骤**：

1. **确认后端熔断器管理 API 是否存在**

```typescript
// 需要搜索 backend 中是否有手动切换熔断器状态的端点
// 如果不存在，需新增 POST /api/v1/monitor/circuit-breaker/{name}/trigger
```

2. **前端增加操作按钮**

```vue
<el-button
  v-if="breaker.state === 'CLOSED'"
  type="danger"
  size="small"
  @click="triggerBreaker(breaker.name)"
>
  手动熔断
</el-button>
<el-button
  v-else
  type="success"
  size="small"
  @click="resetBreaker(breaker.name)"
>
  手动恢复
</el-button>
```

**涉及文件**：
```
backend/routers/monitor/  — 新增熔断器管理端点（如缺失）
src/api/quant/quant-monitor.ts  — 新增 triggerBreaker/resetBreaker API
src/views/quant-analysis/monitor/index.vue  — 新增操作按钮
```

**验收标准**：监控页面 → 点击"手动熔断" → 熔断器状态变为 OPEN → 点击"手动恢复" → 状态变为 CLOSED

---

#### P3-5：资产类型枚举统一（1.5天）

**现状**：`normalizeAssetClass`/`denormalizeAssetClass` 手动维护 `future↔futures`、`option↔options` 映射。

**方案**：后端输出资产类型枚举 API，前端动态消费。

**实施步骤**：

1. **后端新增枚举端点**——`GET /api/v1/asset-classes` 返回 `{ future: 'futures', option: 'options', stock: 'stock' }`
2. **前端移除硬编码映射**——删除 `normalizeAssetClass`/`denormalizeAssetClass`，改用 API 响应
3. **缓存机制**——首次加载后缓存到 localStorage

**涉及文件**：
```
backend/routers/  — 新增资产类型枚举端点
src/api/quant/strategy.ts  — 新增 fetchAssetClasses API
src/utils/asset-class.ts  — 新文件，替代硬编码映射
```

**验收标准**：新增资产类型时 → 只需后端修改 → 前端自动适配

---

#### P3-6：批量操作能力（2天）

**现状**：缺少批量删除、批量导出、批量创建。

**方案**：在列表页面增加多选 + 批量操作工具栏。

**实施步骤**：

1. **回测历史增加批量删除**——多选后点击"批量删除"

```vue
<el-table @selection-change="onSelectionChange">
  <el-table-column type="selection" width="55" />
</el-table>
<el-button :disabled="!selectedRecords.length" @click="batchDelete">
  批量删除（{{ selectedRecords.length }}）
</el-button>
```

2. **因子分析增加批量导出**——选择多个因子后导出 CSV/Excel
3. **告警规则增加批量创建**——基于模板批量创建相似规则

**涉及文件**：
```
src/views/quant-analysis/backtest-hub/index.vue  — 批量删除
src/views/quant-analysis/factor/index.vue        — 批量导出
src/views/quant-analysis/monitor/index.vue       — 批量创建
```

**验收标准**：选择多条记录 → 批量操作按钮可用 → 操作成功后列表刷新

---

## 四、实施优先级矩阵

```
                    影响范围（用户数）
                        高         低
                    ┌─────────┬─────────┐
              高    │ P0-2    │ P0-4    │
    用户痛点         │ P0-3    │ P1-1    │
              低    │ P1-2    │ P2-1    │
                    │ P1-5    │ P2-3    │
                    ├─────────┼─────────┤
              低    │ P1-3    │ P2-2    │
    技术债务         │ P2-6    │ P2-4    │
              高    │ P3-5    │ P2-5    │
                    │         │ P3-4    │
                    └─────────┴─────────┘
```

**建议执行顺序**：
1. P0-4 → P0-2 → P0-3 → P0-1（第 1~2 周）
2. P1-1 → P1-5 → P1-2 → P1-4 → P1-3（第 3~4 周）
3. P2-6 → P2-1 → P2-3 → P2-5 → P2-4 → P2-2（第 5~6 周）
4. P3-1 → P3-3 → P3-4 → P3-5 → P3-6 → P3-2（第 7~8 周）

---

## 五、风险与应对

| 风险 | 概率 | 影响 | 应对方案 |
|------|:---:|:----:|---------|
| 风控参数后端端点实际不可用 | 低 | 高 | 优先验证（P0-1），如不可用则回退到本地默认值 |
| paper-trade 删除后用户投诉 | 中 | 中 | 保留 redirect：`/quant-analysis/paper-trade` → 302 到 `/quant-analysis/backtest` |
| 策略版本 diff 视图性能问题 | 低 | 低 | 使用 virtual scrolling 或限制 diff 行数 |
| SSE 增强后与现有回测不兼容 | 低 | 高 | 增量修改，不改变现有接口签名 |
| 新增路由导致权限检查遗漏 | 中 | 中 | 所有新路由继承父级 roles 配置 |
| 事件总线事件名冲突 | 中 | 中 | 使用命名空间前缀：`quant:strategy:sent-to-backtest` |

---

## 六、预期效果

### 6.1 优化前后对比

| 维度 | 当前评分 | 优化后 | 提升 |
|------|:-------:|:------:|:----:|
| 产品目标匹配度 | 7.5 | 8.5 | +1.0 | 三阶段之间数据流转打通 |
| 模块划分合理性 | 6.5 | 8.0 | +1.5 | paper-trade 移除，实验/工作流明确分工 |
| 功能协同性 | 5.5 | 8.0 | +2.5 | 4 个断链点全部打通 |
| 用户操作路径 | 5.0 | 7.5 | +2.5 | 引导+工作区+错误处理统一 |
| 扩展性 | 7.0 | 8.0 | +1.0 | SSE 增强+资产枚举统一 |
| 稳定性与风控 | 7.0 | 8.5 | +1.5 | 风控全链路验证+模拟交易风控统一 |
| 使用效率 | 6.0 | 8.0 | +2.0 | 参数模板+批量操作+keepAlive优化 |
| **综合** | **6.8** | **8.5** | **+1.7** | |

### 6.2 关键指标

| 指标 | 当前 | 优化后 |
|------|:---:|:------:|
| 核心工作流完成时间（因子→策略→回测→交易） | ~15 分钟（手动操作） | ~3 分钟（自动流转） |
| 页面切换次数（完成一次完整研究） | 5~7 次 | 2~3 次 |
| 错误处理覆盖率（有统一提示的 API 调用） | ~30% | ~90% |
| 首次使用可完成回测的用户比例 | <20% | >60% |
| 内存占用（打开所有页面后） | ~120MB | ~60MB |
