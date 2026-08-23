# 超大 Vue 组件拆分标准与路线图（M2）

## 状态
Accepted（2026-08-21）· 拆分标准定稿 + 路线图 · 示范拆分列入第一步

## 背景
`src/` 下 **55 个 `.vue` 组件 > 600 行**（最大 `QuantTearSheetPanel.vue` 1071 行）。
超大组件 = 模板/脚本/样式三层耦合，阅读与修改成本随行数超线性增长；
与类型门禁（ADR-003）解耦的独立可维护性债务（M2，审计报告定级）。

## 拆分标准（Trigger 与边界）
1. **触发线**：`.vue` 单文件 > 600 行即进入拆分候选；> 900 行优先。
2. **拆分原则**（按优先级）：
   - **模板区块抽取**：`<template>` 内可独立渲染的卡片/表格/表单/图表区 → 子组件（`props` 入、`emit` 出）。
   - **组合式逻辑抽取**：`<script setup>` 内的 watch/computed/事件 → `composables/useXxx.ts`（若与模板强绑定则随模板走）。
   - **样式随块走**：区块专属样式移入子组件 `scoped`；共享 token 留在父级。
3. **边界纪律**：
   - 一次只拆 1 个组件，独立 commit + 验证（`vue-tsc --noEmit` + 相关 vitest + 运行冒烟）。
   - 子组件必须单职责：不做「只是搬行数」的切分（如把 1000 行均分两份无意义）。
   - 不引入新状态管理：跨块共享状态仍用父级 props/emit 或现有 store。
   - 拆完父组件若仍 > 600 行，继续拆下一块，直到降到阈值下。
4. **验收**：父组件行数下降 + 子组件可复用（props/emit 契约清晰）+ 全量 `vue-tsc` EXIT=0 + 相关测试绿。

## 清单（55 个，2026-08-21 统计）
> 完整清单可用命令重新生成：`python -c "import glob;print(sorted((sum(1 for _ in open(f,encoding='utf-8',errors='ignore')),f) for f in glob.glob('src/**/*.vue',recursive=True) if sum(1 for _ in open(f,encoding='utf-8',errors='ignore'))>600),reverse=True)"`

**第一梯队（>900 行，8 个，优先拆）**
| 行数 | 组件 | 拆分方向 |
|---|---|---|
| 1071 | `components/quant-analysis/tearsheet/QuantTearSheetPanel.vue` | 各指标 tab 区块 → `TearSheet*` 子组件（已有 `RoundTripTab.vue` 先例） |
| 1043 | `components/quant-analysis/RiskMetricsPanel.vue` | 风险指标卡/表格区块 → 子组件 |
| 1039 | `views/system/crawler-console/CattleGlobalPanel.vue` | 采集源卡片网格 → `CrawlerSourceCard` 等 |
| 1002 | `components/quant-analysis/BacktestConfig/BacktestConfigInner.vue` | 配置表单分区（参数/数据/高级）→ 子表单组件 |
| 979 | `views/market-analysis/macro-analysis/components/BeefSetArbitrageChart.vue` | 图表配置与图例区块 |
| 901 | `views/market-analysis/data/components/UnifiedPriceTab.vue` | tab 内各价格板块 |
| 901 | `views/article/detail/index.vue` | 文章区块（正文/元数据/相关） |
| 853 | `views/system/gen-codes/index.vue` | 代码生成器分步表单 |

**第二梯队（600-900 行，47 个）**：`art-resource-picker/panel`(849)、`sktime/index`(847)、`CrawlerConfig`(837)、`ImportDataTab`(830)、`CrawlerPanel`(820)、`BrazilLiveCattleSection`(818)、`backtest-hub/index`(813)、`ChartTableCard`(794)、`StrategyParamsBuilder`(793)、`monitor/logs/index`(793)、`AICopilotDrawer`(792)、`WechatOATab`(787) 等（其余 35 个由上述命令生成）。

## 路线图
1. **示范拆分（下一步）**：`BacktestConfigInner.vue`（1002 行）——表单区块最规整、业务耦合低，作为首个样板；完成后把「拆分前/后 diff + 验收记录」回写本文件。
2. 按第一梯队行数降序逐个推进，每个独立 commit。
3. 每拆 5 个回写一次本文件进度。

## 与 H3 的关系
- 拆分不改类型契约：子组件 props 用既有 `BacktestResult` 等具名类型，**不新增 any**（受 B1 git-diff 门禁约束）。
- 拆分过程中顺手收口该组件内的 any（受 B2 标注现状约束，已标注的保持）。

## 示范拆分记录（2026-08-23，已完成 ✅）

**目标组件**：`src/components/quant-analysis/BacktestConfig/BacktestConfigInner.vue`（拆分前 1002 行）

**抽取动作**：将模板中「观察窗口」与「策略参数」两个动态字段区块（共用 number / switch / select / input 四态渲染分支，数据源分别为 `intradayWindowFields` 与 `renderableStrategyParams`，均为 `StrategyParameterField[]`）抽为**一个可复用子组件** `BacktestDynamicFieldsSection.vue`（176 行）。

**契约设计**：
- Props：`title: string`、`fields: StrategyParameterField[]`、`params: BacktestRequest`
- Emit：`'field-change': [key: string, value: unknown]`
- **父级保留 `params` 唯一写入源**：子组件只上抛变更、不直接写 props，避免 `vue/no-mutating-props`；格式化器 `resolveStep` 在子组件内独立调用（`useBacktestConfigFormatters` 为纯函数，无状态）。
- 样式随块走：子组件自带 `<style scoped>`（form-grid / field-block 等专属样式），与既有兄弟组件 `BacktestBaseParamsSection.vue` 自包含样式风格一致。

**验收**：
- `eslint` 父组件 + 子组件：**0 errors / 0 warnings**（含 `no-explicit-any` 无新增逃逸）
- `vue-tsc --noEmit`：**EXIT=0**
- 相关 `vitest`：无（该组件无单测，跳过）

**结果**：父组件 1002 → 929 行（净减 73）。仍 > 600 行，**主因是 `<style scoped>` 占比高（约 480 行）**，非模板/逻辑耦合。

**下一步建议**：
1. 父组件继续降行：可抽剩余静态区块（期货参数 / 期权参数 / CSV 数据 / 特殊数据）为子表单；或把共享 form 样式下沉到全局 SCSS（避免子组件重复拷贝）。
2. 其余 54 个 >600 行组件按第一梯队行数降序（QuantTearSheetPanel 1071 → RiskMetricsPanel 1043 → …）逐个推进，每个独立 commit。
3. 每拆 5 个回写本文件进度。
