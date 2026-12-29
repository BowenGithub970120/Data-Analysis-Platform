<template>
  <!--
    QuantTearSheetPanel.vue
    =======================
    7 类 Tear Sheet 容器，调用 /api/performance/report 获取数据，
    ECharts 渲染所有图表。

    Props:
      result    - BacktestResult 对象
      initialCapital - 初始资金
      rollingWindow  - 滚动窗口（交易日）

    使用示例（在 EvalMetricsPanel / 回测页面中引用）：
      <QuantTearSheetPanel :result="backtestResult" :initial-capital="100000" />
  -->
  <ErrorBoundary fallback-title="绩效 Tear Sheet 加载失败">
    <div class="tear-sheet-panel">
      <!-- 空状态 -->
      <div v-if="!hasResult" class="tsp-empty">
        <i class="ri-bar-chart-grouped-line"></i>
        <p>运行回测后，绩效 Tear Sheet 将显示在此处</p>
      </div>

      <template v-else>
        <!-- Tab 导航 -->
        <div class="tsp-tabs">
          <button
            v-for="tab in tabs"
            :key="tab.key"
            class="tsp-tab"
            :class="{ 'is-active': activeTab === tab.key }"
            @click="switchTab(tab.key)"
          >
            <i :class="tab.icon"></i>
            {{ tab.label }}
          </button>
          <button class="tsp-refresh-btn" :disabled="loading" title="重新计算" @click="loadReport">
            <i class="ri-refresh-line" :class="{ spin: loading }"></i>
          </button>
        </div>

        <!-- 加载状态 -->
        <div v-if="loading" class="tsp-loading">
          <i class="ri-loader-4-line spin"></i>
          <span>正在计算绩效指标...</span>
        </div>

        <!-- 错误提示 -->
        <div v-else-if="error" class="tsp-error">
          <i class="ri-error-warning-line"></i>
          <span>{{ error }}</span>
          <button @click="loadReport">重试</button>
        </div>

        <!-- Tear Sheet 内容区 -->
        <div v-else-if="report" class="tsp-content">
          <!-- Tab 1：收益率概览 -->
          <template v-if="activeTab === 'returns'">
            <div class="tsp-chart-row">
              <TearSheetChartBlock
                title="累计收益率"
                :option="report.tearsheets?.returns?.cum_chart"
                full
              />
            </div>
            <div class="tsp-chart-row">
              <TearSheetChartBlock
                title="月度收益热力图"
                :option="report.tearsheets?.returns?.monthly_heatmap"
                full
                short
              />
            </div>
          </template>

          <!-- Tab 2：回撤分析 -->
          <template v-else-if="activeTab === 'drawdown'">
            <div class="tsp-chart-row">
              <TearSheetChartBlock
                title="资金回撤曲线"
                :option="report.tearsheets?.drawdown?.drawdown_chart"
                full
              />
            </div>
            <div v-if="topDrawdowns.length > 0" class="tsp-drawdown-table">
              <div class="tsp-chart-title">Top {{ topDrawdowns.length }} 最大回撤区间</div>
              <table class="tsp-table">
                <thead>
                  <tr>
                    <th>峰值日期</th>
                    <th>谷底日期</th>
                    <th>恢复日期</th>
                    <th>最大回撤</th>
                    <th>持续天数</th>
                  </tr>
                </thead>
                <tbody>
                  <tr v-for="(dd, i) in topDrawdowns" :key="i">
                    <td>{{ dd.peak_date }}</td>
                    <td>{{ dd.trough_date }}</td>
                    <td>{{ dd.recovery_date }}</td>
                    <td class="down">{{ dd.max_drawdown.toFixed(2) }}%</td>
                    <td>{{ dd.duration_days }}天</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </template>

          <!-- Tab 3：滚动指标 -->
          <template v-else-if="activeTab === 'rolling'">
            <div class="tsp-chart-row tsp-chart-row--2col">
              <TearSheetChartBlock
                :title="`滚动夏普比率（${rollingWindow}日）`"
                :option="report.tearsheets?.rolling?.rolling_sharpe"
                short
              />
              <TearSheetChartBlock
                title="滚动年化波动率"
                :option="report.tearsheets?.rolling?.rolling_vol"
                short
              />
            </div>
            <div class="tsp-chart-row tsp-chart-row--2col">
              <TearSheetChartBlock
                title="滚动最大回撤"
                :option="report.tearsheets?.rolling?.rolling_drawdown"
                short
              />
              <TearSheetChartBlock
                title="滚动 Beta（需基准）"
                :option="report.tearsheets?.rolling?.rolling_beta"
                short
              />
            </div>
          </template>

          <!-- Tab 4：风险指标 -->
          <template v-else-if="activeTab === 'risk'">
            <div class="tsp-chart-row tsp-chart-row--2col">
              <TearSheetChartBlock
                title="风险雷达图"
                :option="report.tearsheets?.risk?.risk_radar"
              />
              <TearSheetChartBlock
                title="收益率分布"
                :option="report.tearsheets?.risk?.return_distribution"
              />
            </div>
            <!-- 风险指标卡 -->
            <div v-if="report.metrics" class="tsp-risk-kpi-grid">
              <div v-for="item in riskKpiItems" :key="item.key" class="tsp-risk-kpi">
                <div class="tsp-risk-kpi__label">{{ item.label }}</div>
                <div class="tsp-risk-kpi__value" :class="item.color">
                  {{ formatMetric(pickMetricValue(report.metrics, item.key), item.format) }}
                </div>
              </div>
            </div>
          </template>

          <!-- Tab 5：能力归因 -->
          <template v-else-if="activeTab === 'ability'">
            <div class="tsp-chart-row">
              <TearSheetChartBlock
                title="Alpha 归因分析"
                :option="report.tearsheets?.ability?.alpha_attribution_chart"
                :message="report.tearsheets?.ability?.message"
                full
              />
            </div>
          </template>

          <!-- Tab 6：交易分析 -->
          <template v-else-if="activeTab === 'transactions'">
            <div class="tsp-chart-row tsp-chart-row--2col">
              <TearSheetChartBlock
                title="盈亏分布"
                :option="report.tearsheets?.transactions?.pnl_histogram"
              />
              <TearSheetChartBlock
                title="交易时间线"
                :option="report.tearsheets?.transactions?.trade_timeline"
              />
            </div>
          </template>

          <!-- Tab 7：全量指标表 -->
          <template v-else-if="activeTab === 'metrics'">
            <div class="tsp-metrics-grid">
              <div v-for="item in allMetricItems" :key="item.key" class="tsp-metric-card">
                <div class="tsp-metric-card__label">{{ item.label }}</div>
                <div
                  class="tsp-metric-card__value"
                  :class="getMetricColor(pickMetricValue(report.metrics, item.key), item)"
                >
                  {{ formatMetric(pickMetricValue(report.metrics, item.key), item.format) }}
                </div>
              </div>
            </div>
          </template>

          <template v-else-if="activeTab === 'roundtrip'">
            <RoundTripTab
              :loading="roundTripLoading"
              :error="roundTripError"
              :data="roundTripData"
              :result="result"
              :initial-capital="initialCapital"
            />
          </template>

          <!-- Tab 9：容量分析 -->
          <template v-else-if="activeTab === 'capacity'">
            <TearSheetCapacityTab
              :loading="capacityLoading"
              :error="capacityError"
              :data="capacityData"
            />
          </template>

          <!-- Tab 10：绩效归因 -->
          <template v-else-if="activeTab === 'attribution'">
            <TearSheetAttributionTab
              :loading="attributionLoading"
              :error="attributionError"
              :data="attributionData"
            />
          </template>
        </div>
      </template>
    </div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { computed, ref } from 'vue'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'
  import type { BacktestResult } from '@/api/quant/backtrader'
  import RoundTripTab from './RoundTripTab.vue'
  import TearSheetChartBlock from './TearSheetChartBlock.vue'
  import TearSheetCapacityTab from './TearSheetCapacityTab.vue'
  import TearSheetAttributionTab from './TearSheetAttributionTab.vue'
  import { useTearSheetReport } from './useTearSheetReport'
  import {
    TEAR_SHEET_TABS,
    RISK_KPI_ITEMS,
    ALL_METRIC_ITEMS,
    formatMetric,
    getMetricColor,
    pickMetricValue
  } from './tearsheet-metrics'

  // ── Props ──────────────────────────────────────────────────────────────────
  const props = withDefaults(
    defineProps<{
      result?: BacktestResult | null
      initialCapital?: number
      rollingWindow?: number
      /** 内嵌在页面区块里时收敛视图：只保留不与其他区块重复的核心图表 */
      compact?: boolean
    }>(),
    {
      result: null,
      initialCapital: 100000,
      rollingWindow: 63,
      compact: false
    }
  )

  // ── 报告数据（主报告 + 三个懒加载 Tab） ──────────────────────────────────────
  const {
    loading,
    error,
    report,
    roundTripLoading,
    roundTripError,
    roundTripData,
    capacityLoading,
    capacityError,
    capacityData,
    attributionLoading,
    attributionError,
    attributionData,
    hasResult,
    topDrawdowns,
    loadReport,
    ensureTabData
  } = useTearSheetReport({
    result: () => props.result,
    initialCapital: () => props.initialCapital,
    rollingWindow: () => props.rollingWindow
  })

  // ── 视图状态 ───────────────────────────────────────────────────────────────
  const activeTab = ref('returns')
  // 紧凑模式（页内嵌入）：风险/归因/容量/滚动等已在页面其他区块或「高级绩效分析」中呈现，
  // 这里只留收益概览与回撤分析，避免在结果页里再套一层 10 个 Tab。
  const INLINE_TAB_KEYS = new Set(['returns', 'drawdown'])
  const tabs = computed(() =>
    props.compact ? TEAR_SHEET_TABS.filter((tab) => INLINE_TAB_KEYS.has(tab.key)) : TEAR_SHEET_TABS
  )
  const riskKpiItems = RISK_KPI_ITEMS
  const allMetricItems = ALL_METRIC_ITEMS

  function switchTab(key: string) {
    activeTab.value = key
    ensureTabData(key)
  }
</script>

<style scoped lang="scss">
  .tear-sheet-panel {
    display: flex;
    flex-direction: column;
    gap: 12px;
    height: 100%;
  }

  .tsp-empty {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 12px;
    align-items: center;
    justify-content: center;
    color: var(--el-text-color-secondary);

    i {
      font-size: 40px;
      opacity: 0.4;
    }

    p {
      font-size: 14px;
    }
  }

  .tsp-tabs {
    display: flex;
    flex-wrap: wrap;
    gap: 4px;
    align-items: center;
    border-bottom: 1px solid var(--el-border-color-light);
  }

  .tsp-tab {
    display: flex;
    gap: 4px;
    align-items: center;
    padding: 7px 12px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
    white-space: nowrap;
    cursor: pointer;
    background: transparent;
    border: none;
    border-bottom: 2px solid transparent;
    transition: all 0.15s;

    &:hover {
      color: var(--el-color-primary);
    }

    &.is-active {
      font-weight: 600;
      color: var(--el-color-primary);
      border-bottom-color: var(--el-color-primary);
    }
  }

  .tsp-refresh-btn {
    padding: 4px 8px;
    margin-left: auto;
    color: var(--el-text-color-secondary);
    cursor: pointer;
    background: transparent;
    border: 1px solid var(--el-border-color);
    border-radius: var(--radius-sm);

    &:hover {
      color: var(--el-color-primary);
      border-color: var(--el-color-primary);
    }

    &:disabled {
      cursor: not-allowed;
      opacity: 0.5;
    }
  }

  .tsp-loading,
  .tsp-error {
    display: flex;
    flex: 1;
    gap: 10px;
    align-items: center;
    justify-content: center;
    font-size: 14px;
    color: var(--el-text-color-secondary);
  }

  .tsp-error {
    color: var(--el-color-danger);

    button {
      padding: 4px 12px;
      font-size: 12px;
      cursor: pointer;
      background: transparent;
      border: 1px solid currentcolor;
      border-radius: 4px;
    }
  }

  .tsp-content {
    display: flex;
    flex: 1;
    flex-direction: column;
    gap: 16px;
    overflow-y: auto;
  }

  .tsp-chart-row {
    display: flex;
    gap: 12px;

    &--2col {
      :deep(.tsp-chart-block) {
        flex: 1;
        min-width: 0;
      }
    }
  }

  .tsp-chart-title {
    margin-bottom: 8px;
    font-size: 13px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .tsp-msg-hint {
    display: flex;
    gap: 8px;
    align-items: center;
    justify-content: center;
    padding: 20px;
    font-size: 13px;
    color: var(--el-text-color-secondary);
    text-align: center;
  }

  // 回撤表格
  .tsp-drawdown-table {
    padding: 12px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: var(--radius-lg);
  }

  .tsp-table {
    width: 100%;
    font-size: 12px;
    border-collapse: collapse;

    th,
    td {
      padding: 6px 10px;
      text-align: left;
      border-bottom: 1px solid var(--el-border-color-lighter);
    }

    th {
      font-size: 11px;
      font-weight: 600;
      color: var(--el-text-color-secondary);
    }
  }

  // 风险 KPI
  .tsp-risk-kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 8px;
  }

  .tsp-risk-kpi {
    padding: 10px 12px;
    background: var(--el-bg-color-page);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
  }

  .tsp-risk-kpi__label {
    margin-bottom: 4px;
    font-size: 11px;
    color: var(--el-text-color-secondary);
  }

  .tsp-risk-kpi__value {
    font-size: 16px;
    font-weight: 700;
  }

  // 全量指标网格
  .tsp-metrics-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(160px, 1fr));
    gap: 8px;
  }

  .tsp-metric-card {
    padding: 10px 14px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: 8px;
  }

  .tsp-metric-card__label {
    margin-bottom: 4px;
    font-size: 11px;
    color: var(--el-text-color-secondary);
  }

  .tsp-metric-card__value {
    font-size: 15px;
    font-weight: 700;
    color: var(--el-text-color-primary);
  }

  // 颜色
  .up {
    color: var(--art-success);
  }

  .down {
    color: var(--art-error);
  }

  .spin {
    animation: spin 1s linear infinite;
  }

  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }

  @media (width <= 1800px) {
    .tsp-risk-kpi-grid {
      grid-template-columns: repeat(6, minmax(0, 1fr));
    }
  }

  @media (max-width: $breakpoint-wide) {
    .tsp-risk-kpi-grid {
      grid-template-columns: repeat(3, minmax(0, 1fr));
    }
  }

  @media (width <= 900px) {
    .tsp-risk-kpi-grid,
    .tsp-metrics-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .tsp-chart-row {
      flex-direction: column;
    }
  }
</style>
