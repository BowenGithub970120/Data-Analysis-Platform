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
              <div class="tsp-chart-block tsp-chart-block--full">
                <div class="tsp-chart-title">累计收益率</div>
                <div ref="cumChartEl" class="tsp-chart"></div>
              </div>
            </div>
            <div class="tsp-chart-row">
              <div class="tsp-chart-block tsp-chart-block--full">
                <div class="tsp-chart-title">月度收益热力图</div>
                <div ref="heatmapEl" class="tsp-chart tsp-chart--short"></div>
              </div>
            </div>
          </template>

          <!-- Tab 2：回撤分析 -->
          <template v-else-if="activeTab === 'drawdown'">
            <div class="tsp-chart-row">
              <div class="tsp-chart-block tsp-chart-block--full">
                <div class="tsp-chart-title">资金回撤曲线</div>
                <div ref="drawdownChartEl" class="tsp-chart"></div>
              </div>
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
              <div class="tsp-chart-block">
                <div class="tsp-chart-title">滚动夏普比率（{{ rollingWindow }}日）</div>
                <div ref="rollingSharpeEl" class="tsp-chart tsp-chart--short"></div>
              </div>
              <div class="tsp-chart-block">
                <div class="tsp-chart-title">滚动年化波动率</div>
                <div ref="rollingVolEl" class="tsp-chart tsp-chart--short"></div>
              </div>
            </div>
            <div class="tsp-chart-row tsp-chart-row--2col">
              <div class="tsp-chart-block">
                <div class="tsp-chart-title">滚动最大回撤</div>
                <div ref="rollingDdEl" class="tsp-chart tsp-chart--short"></div>
              </div>
              <div class="tsp-chart-block">
                <div class="tsp-chart-title">滚动 Beta（需基准）</div>
                <div ref="rollingBetaEl" class="tsp-chart tsp-chart--short"></div>
              </div>
            </div>
          </template>

          <!-- Tab 4：风险指标 -->
          <template v-else-if="activeTab === 'risk'">
            <div class="tsp-chart-row tsp-chart-row--2col">
              <div class="tsp-chart-block">
                <div class="tsp-chart-title">风险雷达图</div>
                <div ref="riskRadarEl" class="tsp-chart"></div>
              </div>
              <div class="tsp-chart-block">
                <div class="tsp-chart-title">收益率分布</div>
                <div ref="returnDistEl" class="tsp-chart"></div>
              </div>
            </div>
            <!-- 风险指标卡 -->
            <div v-if="report.metrics" class="tsp-risk-kpi-grid">
              <div v-for="item in riskKpiItems" :key="item.key" class="tsp-risk-kpi">
                <div class="tsp-risk-kpi__label">{{ item.label }}</div>
                <div class="tsp-risk-kpi__value" :class="item.color">
                  {{ formatMetric(report.metrics[item.key], item.format) }}
                </div>
              </div>
            </div>
          </template>

          <!-- Tab 5：能力归因 -->
          <template v-else-if="activeTab === 'ability'">
            <div class="tsp-chart-row">
              <div class="tsp-chart-block tsp-chart-block--full">
                <div class="tsp-chart-title">Alpha 归因分析</div>
                <div v-if="report.tearsheets?.ability?.message" class="tsp-msg-hint">
                  <i class="ri-information-line"></i>
                  {{ report.tearsheets.ability.message }}
                </div>
                <div v-else ref="alphaChartEl" class="tsp-chart"></div>
              </div>
            </div>
          </template>

          <!-- Tab 6：交易分析 -->
          <template v-else-if="activeTab === 'transactions'">
            <div class="tsp-chart-row tsp-chart-row--2col">
              <div class="tsp-chart-block">
                <div class="tsp-chart-title">盈亏分布</div>
                <div ref="pnlHistEl" class="tsp-chart"></div>
              </div>
              <div class="tsp-chart-block">
                <div class="tsp-chart-title">交易时间线</div>
                <div ref="tradeTimelineEl" class="tsp-chart"></div>
              </div>
            </div>
          </template>

          <!-- Tab 7：全量指标表 -->
          <template v-else-if="activeTab === 'metrics'">
            <div class="tsp-metrics-grid">
              <div v-for="item in allMetricItems" :key="item.key" class="tsp-metric-card">
                <div class="tsp-metric-card__label">{{ item.label }}</div>
                <div
                  class="tsp-metric-card__value"
                  :class="getMetricColor(report.metrics?.[item.key], item)"
                >
                  {{ formatMetric(report.metrics?.[item.key], item.format) }}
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
            <div v-if="capacityLoading" class="tsp-loading">
              <i class="ri-loader-4-line spin"></i><span>正在分析策略容量...</span>
            </div>
            <div v-else-if="capacityError" class="tsp-msg-hint">
              <i class="ri-information-line"></i> {{ capacityError }}
            </div>
            <template v-else-if="capacityData">
              <div v-if="capacityData.message" class="tsp-msg-hint">
                <i class="ri-information-line"></i> {{ capacityData.message }}
              </div>
              <template v-else>
                <!-- 汇总 KPI -->
                <div v-if="capacityData.summary" class="tsp-risk-kpi-grid">
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">容量评级</div>
                    <div class="tsp-risk-kpi__value">{{ capacityData.summary.capacity_band }}</div>
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">容量评分</div>
                    <div
                      class="tsp-risk-kpi__value"
                      :class="capacityData.summary.capacity_score >= 60 ? 'up' : 'down'"
                    >
                      {{ capacityData.summary.capacity_score?.toFixed(1) }}
                    </div>
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">日均成交额</div>
                    <div class="tsp-risk-kpi__value">
                      ¥{{ (capacityData.summary.avg_daily_dollars / 10000).toFixed(2) }}万
                    </div>
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">P95 参与率</div>
                    <div class="tsp-risk-kpi__value"
                      >{{ (capacityData.summary.p95_participation * 100).toFixed(2) }}%</div
                    >
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">估算容量上限</div>
                    <div class="tsp-risk-kpi__value">
                      ¥{{ (capacityData.summary.estimated_capacity_dollars / 10000).toFixed(0) }}万
                    </div>
                  </div>
                </div>
                <!-- 图表 -->
                <div class="tsp-chart-row tsp-chart-row--2col">
                  <div class="tsp-chart-block">
                    <div class="tsp-chart-title">市场参与率分布</div>
                    <div ref="capParticipationEl" class="tsp-chart tsp-chart--short"></div>
                  </div>
                  <div class="tsp-chart-block">
                    <div class="tsp-chart-title">容量压力测试</div>
                    <div ref="capStressEl" class="tsp-chart tsp-chart--short"></div>
                  </div>
                </div>
              </template>
            </template>
          </template>

          <!-- Tab 10：绩效归因 -->
          <template v-else-if="activeTab === 'attribution'">
            <div v-if="attributionLoading" class="tsp-loading">
              <i class="ri-loader-4-line spin"></i><span>正在计算绩效归因...</span>
            </div>
            <div v-else-if="attributionError" class="tsp-msg-hint">
              <i class="ri-information-line"></i> {{ attributionError }}
            </div>
            <template v-else-if="attributionData">
              <div v-if="attributionData.message" class="tsp-msg-hint">
                <i class="ri-information-line"></i> {{ attributionData.message }}
              </div>
              <template v-else>
                <!-- 汇总 KPI -->
                <div v-if="attributionData.summary" class="tsp-risk-kpi-grid">
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">组合总收益</div>
                    <div
                      class="tsp-risk-kpi__value"
                      :class="attributionData.summary.total_return >= 0 ? 'up' : 'down'"
                    >
                      {{ (attributionData.summary.total_return * 100).toFixed(2) }}%
                    </div>
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">基准总收益</div>
                    <div class="tsp-risk-kpi__value">
                      {{ (attributionData.summary.benchmark_total_return * 100).toFixed(2) }}%
                    </div>
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">Alpha</div>
                    <div
                      class="tsp-risk-kpi__value"
                      :class="attributionData.summary.alpha >= 0 ? 'up' : 'down'"
                    >
                      {{ (attributionData.summary.alpha * 100).toFixed(2) }}%
                    </div>
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">Beta</div>
                    <div class="tsp-risk-kpi__value">{{
                      attributionData.summary.beta?.toFixed(3)
                    }}</div>
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">信息比率</div>
                    <div class="tsp-risk-kpi__value">{{
                      attributionData.summary.information_ratio?.toFixed(3)
                    }}</div>
                  </div>
                  <div class="tsp-risk-kpi">
                    <div class="tsp-risk-kpi__label">换手摩擦</div>
                    <div class="tsp-risk-kpi__value down">
                      {{ (attributionData.summary.turnover_drag * 100).toFixed(2) }}%
                    </div>
                  </div>
                </div>
                <!-- 瀑布图 -->
                <div class="tsp-chart-row">
                  <div class="tsp-chart-block tsp-chart-block--full">
                    <div class="tsp-chart-title">收益归因瀑布图</div>
                    <div ref="attrWaterfallEl" class="tsp-chart"></div>
                  </div>
                </div>
              </template>
            </template>
          </template>
        </div>
      </template>
    </div>
  </ErrorBoundary>
</template>

<script setup lang="ts">
  import { echarts } from '@/plugins/echarts'
  import { ref, watch, nextTick, onUnmounted, computed } from 'vue'
  import { ElMessage } from '@/utils/element'
  import ErrorBoundary from '@/components/core/feedback/ErrorBoundary.vue'
  import type { BacktestResult } from '@/api/quant/backtrader'
  import RoundTripTab from './RoundTripTab.vue'
  import {
    performanceApi,
    type PerformanceReport,
    type PerfMetrics,
    type RoundTripAnalysisResult,
    type CapacityAnalysisResult,
    type AttributionAnalysisResult
  } from '@/api/quant/performance'

  // ── Props ──────────────────────────────────────────────────────────────────
  const props = withDefaults(
    defineProps<{
      result?: BacktestResult | null
      initialCapital?: number
      rollingWindow?: number
    }>(),
    {
      initialCapital: 100000,
      rollingWindow: 63
    }
  )

  // ── State ──────────────────────────────────────────────────────────────────
  const activeTab = ref('returns')
  const loading = ref(false)
  const error = ref('')
  const report = ref<PerformanceReport | null>(null)

  // 新增三个 Tab 的独立数据状态
  const roundTripLoading = ref(false)
  const roundTripError = ref('')
  const roundTripData = ref<RoundTripAnalysisResult | null>(null)

  const capacityLoading = ref(false)
  const capacityError = ref('')
  const capacityData = ref<CapacityAnalysisResult | null>(null)

  const attributionLoading = ref(false)
  const attributionError = ref('')
  const attributionData = ref<AttributionAnalysisResult | null>(null)

  // ECharts DOM refs（原有）
  const cumChartEl = ref<HTMLElement>()
  const heatmapEl = ref<HTMLElement>()
  const drawdownChartEl = ref<HTMLElement>()
  const rollingSharpeEl = ref<HTMLElement>()
  const rollingVolEl = ref<HTMLElement>()
  const rollingDdEl = ref<HTMLElement>()
  const rollingBetaEl = ref<HTMLElement>()
  const riskRadarEl = ref<HTMLElement>()
  const returnDistEl = ref<HTMLElement>()
  const alphaChartEl = ref<HTMLElement>()
  const pnlHistEl = ref<HTMLElement>()
  const tradeTimelineEl = ref<HTMLElement>()

  // 新增 Tab 的 ECharts DOM refs
  const rtHoldingEl = ref<HTMLElement>()
  const rtScatterEl = ref<HTMLElement>()
  const capParticipationEl = ref<HTMLElement>()
  const capStressEl = ref<HTMLElement>()
  const attrWaterfallEl = ref<HTMLElement>()

  const echartsInstances: ReturnType<typeof echarts.init>[] = []
  const resizeHandlers = new Map<ReturnType<typeof echarts.init>, () => void>()

  // ── Computed ───────────────────────────────────────────────────────────────
  const hasResult = computed(() => !!props.result?.equity_curve?.length)
  const topDrawdowns = computed(() => report.value?.tearsheets?.drawdown?.top_drawdowns ?? [])

  // ── Tabs ───────────────────────────────────────────────────────────────────
  const tabs = [
    { key: 'returns', label: '收益概览', icon: 'ri-line-chart-line' },
    { key: 'drawdown', label: '回撤分析', icon: 'ri-arrow-down-line' },
    { key: 'rolling', label: '滚动指标', icon: 'ri-loop-left-line' },
    { key: 'risk', label: '风险分析', icon: 'ri-shield-line' },
    { key: 'ability', label: '能力归因', icon: 'ri-bar-chart-grouped-line' },
    { key: 'transactions', label: '交易分析', icon: 'ri-exchange-line' },
    { key: 'metrics', label: '全量指标', icon: 'ri-table-line' },
    { key: 'roundtrip', label: 'Round-Trip', icon: 'ri-refresh-line' },
    { key: 'capacity', label: '容量分析', icon: 'ri-scales-line' },
    { key: 'attribution', label: '绩效归因', icon: 'ri-pie-chart-2-line' }
  ]

  // ── 风险 KPI 定义 ──────────────────────────────────────────────────────────
  const riskKpiItems = [
    { key: 'var_95', label: 'VaR(95%)', format: 'pct', color: 'down' },
    { key: 'cvar_95', label: 'CVaR(95%)', format: 'pct', color: 'down' },
    { key: 'skewness', label: '偏度', format: 'num2', color: '' },
    { key: 'kurtosis', label: '峰度', format: 'num2', color: '' },
    { key: 'downside_volatility', label: '下行波动率', format: 'pct', color: '' },
    { key: 'tail_ratio', label: 'Tail Ratio', format: 'num2', color: '' }
  ] as const

  // ── 全量指标定义 ────────────────────────────────────────────────────────────
  const allMetricItems = [
    { key: 'total_return', label: '总收益', format: 'pct', higherBetter: true },
    { key: 'annual_return', label: '年化收益', format: 'pct', higherBetter: true },
    { key: 'sharpe_ratio', label: '夏普比率', format: 'num2', higherBetter: true },
    { key: 'calmar_ratio', label: '卡玛比率', format: 'num2', higherBetter: true },
    { key: 'sortino_ratio', label: '索提诺比率', format: 'num2', higherBetter: true },
    { key: 'omega_ratio', label: 'Omega 比率', format: 'num2', higherBetter: true },
    { key: 'max_drawdown', label: '最大回撤', format: 'pct', higherBetter: false },
    { key: 'max_drawdown_duration', label: '回撤持续(日)', format: 'int', higherBetter: false },
    { key: 'volatility', label: '年化波动率', format: 'pct', higherBetter: false },
    { key: 'alpha', label: 'Alpha', format: 'pct', higherBetter: true },
    { key: 'beta', label: 'Beta', format: 'num2', higherBetter: null },
    { key: 'information_ratio', label: '信息比率', format: 'num2', higherBetter: true },
    { key: 'win_rate', label: '胜率', format: 'pct', higherBetter: true },
    { key: 'avg_win', label: '平均盈利', format: 'pct', higherBetter: true },
    { key: 'avg_loss', label: '平均亏损', format: 'pct', higherBetter: false },
    { key: 'skewness', label: '偏度', format: 'num2', higherBetter: null },
    { key: 'kurtosis', label: '峰度', format: 'num2', higherBetter: null },
    { key: 'var_95', label: 'VaR(95%)', format: 'pct', higherBetter: false },
    { key: 'cvar_95', label: 'CVaR(95%)', format: 'pct', higherBetter: false },
    { key: 'tail_ratio', label: 'Tail Ratio', format: 'num2', higherBetter: true },
    { key: 'downside_volatility', label: '下行波动率', format: 'pct', higherBetter: false }
  ] as const

  // ── 核心方法 ───────────────────────────────────────────────────────────────

  watch(
    () => props.result,
    (newResult) => {
      if (newResult?.equity_curve?.length) {
        // 重置懒加载数据
        roundTripData.value = null
        capacityData.value = null
        attributionData.value = null
        loadReport()
      }
    },
    { deep: false }
  )

  async function loadReport() {
    if (!props.result?.equity_curve?.length) return
    loading.value = true
    error.value = ''
    try {
      report.value = await performanceApi.report(props.result, {
        initialCapital: props.initialCapital,
        rollingWindow: props.rollingWindow
      })
      await nextTick()
      renderCharts()
    } catch (e: unknown) {
      error.value = e instanceof Error ? e.message : '绩效计算失败'
      ElMessage.warning(`Tear Sheet 计算失败：${error.value}`)
    } finally {
      loading.value = false
    }
  }

  // 懒加载：Round-Trip
  async function loadRoundTrip() {
    if (roundTripData.value || roundTripLoading.value || !props.result) return
    roundTripLoading.value = true
    roundTripError.value = ''
    try {
      roundTripData.value = await performanceApi.roundTrip(props.result, {
        initialCapital: props.initialCapital
      })
      await nextTick()
      renderRoundTripCharts()
    } catch (e: unknown) {
      roundTripError.value = e instanceof Error ? e.message : 'Round-Trip 分析失败'
    } finally {
      roundTripLoading.value = false
    }
  }

  // 懒加载：容量分析
  async function loadCapacity() {
    if (capacityData.value || capacityLoading.value || !props.result) return
    capacityLoading.value = true
    capacityError.value = ''
    try {
      capacityData.value = await performanceApi.capacity(props.result, {
        initialCapital: props.initialCapital
      })
      await nextTick()
      renderCapacityCharts()
    } catch (e: unknown) {
      capacityError.value = e instanceof Error ? e.message : '容量分析失败'
    } finally {
      capacityLoading.value = false
    }
  }

  // 懒加载：绩效归因
  async function loadAttribution() {
    if (attributionData.value || attributionLoading.value || !props.result) return
    attributionLoading.value = true
    attributionError.value = ''
    try {
      attributionData.value = await performanceApi.attribution(props.result, {
        initialCapital: props.initialCapital
      })
      await nextTick()
      renderAttributionCharts()
    } catch (e: unknown) {
      attributionError.value = e instanceof Error ? e.message : '绩效归因计算失败'
    } finally {
      attributionLoading.value = false
    }
  }

  function switchTab(key: string) {
    activeTab.value = key
    nextTick(() => {
      switch (key) {
        case 'roundtrip':
          loadRoundTrip()
          break
        case 'capacity':
          loadCapacity()
          break
        case 'attribution':
          loadAttribution()
          break
        default:
          renderCharts()
          break
      }
    })
  }

  function disposeCharts() {
    resizeHandlers.forEach((handler) => window.removeEventListener('resize', handler))
    resizeHandlers.clear()
    echartsInstances.forEach((inst) => inst.dispose())
    echartsInstances.length = 0
  }

  function normalizeChartOption(option: unknown): Record<string, unknown> {
    if (!option || typeof option !== 'object') return option as unknown as Record<string, unknown>

    // structuredClone 无法序列化函数（如 ECharts formatter），直接用 JSON clone

    let normalized: Record<string, unknown>
    try {
      normalized = JSON.parse(JSON.stringify(option))
    } catch (error: unknown) {
      console.error('[QuantTearSheetPanel->normalizeChartOption] error:', error)
      console.warn('[TearSheet] normalizeChartOption: JSON serialize failed, using original option')
      return option as unknown as Record<string, unknown>
    }
    const hasSeries = Array.isArray(normalized.series) && normalized.series.length > 0

    normalized.tooltip ??= { trigger: 'axis' }
    normalized.grid ??= { left: '8%', right: '4%', top: 32, bottom: 56, containLabel: true }

    if (normalized.legend === undefined && hasSeries) {
      normalized.legend = { top: 0 }
    }

    const xAxisList = Array.isArray(normalized.xAxis)
      ? normalized.xAxis
      : normalized.xAxis
        ? [normalized.xAxis]
        : []

    if (xAxisList.length > 0) {
      normalized.dataZoom = (normalized.dataZoom as unknown[] | undefined)?.length
        ? normalized.dataZoom
        : [
            {
              type: 'inside',
              xAxisIndex: xAxisList.map((_: unknown, index: number) => index),
              start: 0,
              end: 100
            },
            {
              type: 'slider',
              xAxisIndex: xAxisList.map((_: unknown, index: number) => index),
              bottom: 10,
              height: 18,
              start: 0,
              end: 100
            }
          ]
    }

    if (Array.isArray(normalized.series)) {
      normalized.series = (normalized.series as Array<Record<string, unknown>>).map((series) => {
        if (series?.type === 'scatter' && Array.isArray(series.data)) {
          series.data = (series.data as unknown[])
            .map((point) => {
              if (!Array.isArray(point) || point.length < 2) return point
              const dateValue = String(point[0])
              if (point[1] == null) {
                return null
              }
              return [dateValue.slice(0, 10), point[1]]
            })
            .filter(Boolean)
        }
        return series
      })
    }

    return normalized
  }

  function renderCharts() {
    if (!report.value) return
    const ts = report.value.tearsheets

    disposeCharts()

    const initChart = (el: HTMLElement | undefined, option: unknown) => {
      if (
        !el ||
        !option ||
        typeof option !== 'object' ||
        !Object.keys(option as Record<string, unknown>).length
      )
        return
      const chart = echarts.init(el)
      const resize = () => chart.resize()
      chart.setOption(normalizeChartOption(option), true)
      window.addEventListener('resize', resize)
      resizeHandlers.set(chart, resize)
      echartsInstances.push(chart)
    }

    switch (activeTab.value) {
      case 'returns':
        initChart(cumChartEl.value, ts?.returns?.cum_chart)
        initChart(heatmapEl.value, ts?.returns?.monthly_heatmap)
        break
      case 'drawdown':
        initChart(drawdownChartEl.value, ts?.drawdown?.drawdown_chart)
        break
      case 'rolling':
        initChart(rollingSharpeEl.value, ts?.rolling?.rolling_sharpe)
        initChart(rollingVolEl.value, ts?.rolling?.rolling_vol)
        initChart(rollingDdEl.value, ts?.rolling?.rolling_drawdown)
        initChart(rollingBetaEl.value, ts?.rolling?.rolling_beta)
        break
      case 'risk':
        initChart(riskRadarEl.value, ts?.risk?.risk_radar)
        initChart(returnDistEl.value, ts?.risk?.return_distribution)
        break
      case 'ability':
        initChart(alphaChartEl.value, ts?.ability?.alpha_attribution_chart)
        break
      case 'transactions':
        initChart(pnlHistEl.value, ts?.transactions?.pnl_histogram)
        initChart(tradeTimelineEl.value, ts?.transactions?.trade_timeline)
        break
    }
  }

  function renderRoundTripCharts() {
    if (!roundTripData.value) return
    const initChart = (el: HTMLElement | undefined, option: unknown) => {
      if (
        !el ||
        !option ||
        typeof option !== 'object' ||
        !Object.keys(option as Record<string, unknown>).length
      )
        return
      const chart = echarts.init(el)
      const resize = () => chart.resize()
      chart.setOption(normalizeChartOption(option), true)
      window.addEventListener('resize', resize)
      resizeHandlers.set(chart, resize)
      echartsInstances.push(chart)
    }
    initChart(rtHoldingEl.value, roundTripData.value.holding_days_chart)
    initChart(rtScatterEl.value, roundTripData.value.pnl_scatter)
  }

  function renderCapacityCharts() {
    if (!capacityData.value) return
    const initChart = (el: HTMLElement | undefined, option: unknown) => {
      if (
        !el ||
        !option ||
        typeof option !== 'object' ||
        !Object.keys(option as Record<string, unknown>).length
      )
        return
      const chart = echarts.init(el)
      const resize = () => chart.resize()
      chart.setOption(normalizeChartOption(option), true)
      window.addEventListener('resize', resize)
      resizeHandlers.set(chart, resize)
      echartsInstances.push(chart)
    }
    initChart(capParticipationEl.value, capacityData.value.participation_chart)
    initChart(capStressEl.value, capacityData.value.stress_capacity_chart)
  }

  function renderAttributionCharts() {
    if (!attributionData.value) return
    if (attributionData.value.waterfall_chart && attrWaterfallEl.value) {
      const chart = echarts.init(attrWaterfallEl.value)
      const resize = () => chart.resize()
      chart.setOption(normalizeChartOption(attributionData.value.waterfall_chart), true)
      window.addEventListener('resize', resize)
      resizeHandlers.set(chart, resize)
      echartsInstances.push(chart)
    }
  }

  onUnmounted(() => {
    disposeCharts()
  })

  // ── 格式化工具 ────────────────────────────────────────────────────────────

  function formatMetric(val: number | null | undefined, format: string): string {
    if (val === null || val === undefined) return '—'
    switch (format) {
      case 'pct':
        return `${(val * 100).toFixed(2)}%`
      case 'num2':
        return val.toFixed(2)
      case 'int':
        return String(Math.round(val))
      default:
        return String(val)
    }
  }

  function getMetricColor(
    val: number | null | undefined,
    item: { higherBetter: boolean | null }
  ): string {
    if (val === null || val === undefined) return ''
    if (item.higherBetter === null) return ''
    return item.higherBetter ? (val >= 0 ? 'up' : 'down') : val <= 0 ? 'up' : 'down'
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
      .tsp-chart-block {
        flex: 1;
        min-width: 0;
      }
    }
  }

  .tsp-chart-block {
    flex: 1;
    min-width: 0;
    padding: 12px;
    background: var(--el-bg-color);
    border: 1px solid var(--el-border-color-lighter);
    border-radius: var(--radius-lg);

    &--full {
      flex: none;
      width: 100%;
    }
  }

  .tsp-chart-title {
    margin-bottom: 8px;
    font-size: 13px;
    font-weight: 600;
    color: var(--el-text-color-primary);
  }

  .tsp-chart {
    width: 100%;
    height: 260px;

    &--short {
      height: 200px;
    }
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
