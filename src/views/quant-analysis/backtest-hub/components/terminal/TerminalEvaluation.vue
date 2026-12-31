<template>
  <div class="tm-view">
    <div class="tm-grid-2">
      <div class="tm-block">
        <div class="tm-block__h"
          ><b>滚动夏普（63 日）</b><span>窗口 63 交易日 · 年化 √252</span></div
        >
        <TerminalChart :option="sharpeOption" height="220px" label="63 日滚动夏普比率" />
      </div>
      <div class="tm-block">
        <div class="tm-block__h"
          ><b>滚动年化波动（63 日）</b><span>窗口 63 交易日 · 年化 √252</span></div
        >
        <TerminalChart :option="volOption" height="220px" label="63 日滚动年化波动率" />
      </div>
    </div>

    <!-- 收益归因：按正确分解绘制（后端 waterfall 重复扣换手拖累，见设计说明第 10 节） -->
    <div class="tm-block">
      <div class="tm-block__h">
        <b>收益归因</b>
        <span>总收益 = 市场 Beta 贡献 + Alpha 残差 − 交易成本</span>
      </div>
      <TerminalChart
        v-if="waterfallItems.length"
        :option="waterfallChart"
        height="240px"
        label="收益归因瀑布图"
      />
      <div v-else class="tm-empty">需基准净值与成交佣金；当前无基准，归因瀑布不展示（不填 0）</div>
    </div>

    <!-- 全量指标矩阵：29+ 项按指标组分列，标注来源层 -->
    <div class="tm-block">
      <div class="tm-block__h">
        <b>全量指标</b>
        <span
          >{{ totalMetrics }} 项 · {{ groups.length }} 组 · 口径 {{ sourceLabel
          }}{{ perfLoading ? ' · 加载中' : '' }}</span
        >
      </div>
      <div v-if="groups.length" class="tm-mx">
        <div v-for="g in groups" :key="g.name" class="tm-mx__g">
          <h4
            >{{ g.name }}<em>{{ g.metrics.length }} 项</em></h4
          >
          <div v-for="m in g.metrics" :key="m.label" class="tm-mx__row">
            <span>{{ m.label }}</span>
            <b>{{ m.value }}</b>
            <i :title="sourceTitle(m.source)">{{ sourceShort(m.source) }}</i>
          </div>
        </div>
      </div>
      <div v-else class="tm-empty">暂无指标样本</div>
    </div>

    <div v-if="yearlySummaryRows.length" class="tm-block">
      <div class="tm-block__h"
        ><b>年度绩效拆解</b><span>按年度聚合，与上方全量指标不重复</span></div
      >
      <div class="tm-tbl-wrap">
        <table class="tm-tbl">
          <thead>
            <tr>
              <th>年份</th><th class="num">年度收益</th><th class="num">波动</th> <th>最佳月</th
              ><th>最差月</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="row in yearlySummaryRows" :key="String(row.year)">
              <td>{{ row.year }}</td>
              <td class="num" :class="Number(row.return) >= 0 ? 'is-up' : 'is-down'">
                {{ formatPercent(Number(row.return)) }}
              </td>
              <td class="num">{{ formatPercent(Number(row.volatility)) }}</td>
              <td>{{ row.bestMonth }}</td>
              <td>{{ row.worstMonth }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>

    <!-- 深度下钻：Tear Sheet 弹窗 + 后端 5 个高级分析接口（能力不丢） -->
    <div class="tm-block">
      <div class="tm-block__h"
        ><b>深度下钻</b><span>Tear Sheet 10 类图表 · 高级绩效分析 5 个接口</span></div
      >
      <div class="tm-drill">
        <el-button size="small" @click="showTearSheet = true">
          <i class="ri-external-link-line"></i> 打开 Tear Sheet
        </el-button>
        <span class="tm-drill__note"
          >因子暴露在无真实因子时为合成数据，仅此折叠内可见，不进主视图</span
        >
      </div>
      <el-collapse v-model="activePanels">
        <el-collapse-item
          v-for="panel in analysisPanels"
          :key="panel.key"
          :title="panel.label"
          :name="panel.key"
        >
          <div v-if="advancedAnalyses[panel.key].loading.value" class="tm-empty">加载中...</div>
          <div v-else-if="advancedAnalyses[panel.key].result.value" class="tm-analysis-chart">
            <div :ref="setAnalysisRef(panel.key)" class="tm-analysis-chart__canvas"></div>
          </div>
          <div v-else class="tm-empty">暂无数据（接口未返回样本）</div>
        </el-collapse-item>
      </el-collapse>
    </div>

    <el-dialog
      v-model="showTearSheet"
      title="Pyfolio Tear Sheet 深度分析"
      width="min(82vw, calc(100vw - 32px))"
      top="5vh"
    >
      <QuantTearSheetPanel
        v-if="showTearSheet"
        :result="normalizedResult || undefined"
        :initial-capital="initialCapital"
      />
    </el-dialog>
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, ref, watch, type PropType } from 'vue'
  import { formatPercent } from '@/utils/format'
  import type { EChartsCoreOption } from '@/api/quant/performance'
  import type { BacktestResult } from '@/api/quant/backtrader'
  import QuantTearSheetPanel from '@/components/quant-analysis/tearsheet/QuantTearSheetPanel.vue'
  import { usePerformanceAnalysis } from '../../composables/usePerformanceAnalysis'
  import type { MetricSource, TerminalMetricGroup } from '../../composables/useTerminalMetrics'
  import { rollingLineOption, waterfallOption } from './chartOptions'
  import TerminalChart from './TerminalChart.vue'
  import { echarts } from '@/plugins/echarts'

  interface YearlyRow {
    year: string | number
    return: number
    volatility: number
    bestMonth: string
    worstMonth: string
  }

  const props = defineProps({
    groups: { type: Array as PropType<TerminalMetricGroup[]>, required: true },
    totalMetrics: { type: Number, required: true },
    sourceLabel: { type: String, default: '' },
    perfLoading: { type: Boolean, default: false },
    returns: { type: Array as PropType<number[]>, required: true },
    dates: { type: Array as PropType<string[]>, required: true },
    attribution: { type: Object as PropType<Record<string, unknown> | null>, default: null },
    initialCapital: { type: Number, required: true },
    yearlySummaryRows: { type: Array as PropType<YearlyRow[]>, default: () => [] },
    latestBacktestResult: {
      type: Object as PropType<Record<string, unknown> | null>,
      default: null
    },
    normalizeBacktraderResult: {
      type: Function as PropType<(result: unknown, capital: number) => unknown>,
      required: true
    }
  })

  const WINDOW = 63
  const RF = 0.03 / 252
  const mean = (a: number[]) => (a.length ? a.reduce((s, v) => s + v, 0) / a.length : 0)
  const sd = (a: number[]) =>
    a.length < 2 ? 0 : Math.sqrt(a.reduce((s, v) => s + (v - mean(a)) ** 2, 0) / (a.length - 1))

  function rolling(fn: (win: number[]) => number): Array<number | null> {
    return props.returns.map((_, i) =>
      i < WINDOW - 1 ? null : Number(fn(props.returns.slice(i - WINDOW + 1, i + 1)).toFixed(4))
    )
  }

  const rollingDates = computed(() =>
    props.dates.length > props.returns.length ? props.dates.slice(1) : props.dates
  )

  const sharpeOption = computed<EChartsCoreOption>(() =>
    rollingLineOption(
      rollingDates.value,
      rolling((w) => ((mean(w) - RF) / (sd(w) || 1)) * Math.sqrt(252)),
      '滚动夏普',
      'primary',
      (v) => v.toFixed(1),
      true
    )
  )

  const volOption = computed<EChartsCoreOption>(() =>
    rollingLineOption(
      rollingDates.value,
      rolling((w) => sd(w) * Math.sqrt(252)),
      '滚动年化波动',
      'warning',
      (v) => `${(v * 100).toFixed(0)}%`
    )
  )

  /** 归因：优先用后端 summary 的正确分解，忽略后端 waterfall（重复扣换手拖累） */
  const waterfallItems = computed(() => {
    const summary = props.attribution?.summary
    if (!summary || typeof summary !== 'object') return []
    const s = summary as Record<string, unknown>
    const total = Number(s.total_return)
    const beta = Number(s.beta)
    const bench = Number(s.benchmark_total_return)
    if (!Number.isFinite(total) || !Number.isFinite(beta) || !Number.isFinite(bench)) return []
    const betaPart = beta * bench
    const costAbs = Number(s.commission_cost)
    const drag = Number(s.turnover_drag)
    const cost =
      Number.isFinite(costAbs) && costAbs > 0
        ? costAbs / (props.initialCapital || 100000)
        : Number.isFinite(drag)
          ? drag
          : 0
    const residual = total - betaPart + cost
    return [
      { name: '总收益', value: total, total: true },
      { name: '市场 Beta 贡献', value: betaPart, total: false },
      { name: '交易成本', value: -cost, total: false },
      { name: 'Alpha 残差', value: residual, total: false }
    ]
  })

  const waterfallChart = computed<EChartsCoreOption>(() => waterfallOption(waterfallItems.value))

  const sourceShort = (src: MetricSource): string =>
    ({ empyrical: 'emp', engine: '引擎', local: '本地', none: '—' })[src]
  const sourceTitle = (src: MetricSource): string =>
    ({
      empyrical: '后端 /api/performance empyrical 口径',
      engine: '回测引擎落库字段',
      local: '页内按同公式自算',
      none: '无样本，如实显示 N/A'
    })[src]

  // ── Tear Sheet ────────────────────────────────────────────────
  const showTearSheet = ref(false)
  const normalizedResult = computed<BacktestResult | null>(
    () =>
      (props.normalizeBacktraderResult(
        props.latestBacktestResult,
        props.initialCapital
      ) as BacktestResult | null) || null
  )
  defineExpose({
    openTearSheet: () => {
      showTearSheet.value = true
    }
  })

  // ── 高级绩效分析（保留 5 个接口出口）────────────────────────
  const latestResultComputed = computed(() => props.latestBacktestResult)
  const capitalComputed = computed(() => props.initialCapital)
  const { advancedAnalyses } = usePerformanceAnalysis(latestResultComputed, capitalComputed)
  const analysisPanels = [
    { key: 'factorExposure', label: '因子暴露（合成数据，仅下钻）' },
    { key: 'attribution', label: '归因分析' },
    { key: 'roundTrip', label: '往返交易分析' },
    { key: 'capacity', label: '容量分析' },
    { key: 'rolling', label: '滚动指标（后端口径）' }
  ] as const
  const activePanels = ref<string[]>([])
  const analysisEls: Record<string, HTMLElement | undefined> = {}
  const setAnalysisRef = (key: string) => (el: unknown) => {
    analysisEls[key] = el instanceof HTMLElement ? el : undefined
  }

  // 折叠展开后按接口返回的 ECharts option 重绘（容器隐藏时 init 会得 0 尺寸）
  watch([activePanels, latestResultComputed], async () => {
    await nextTick()
    for (const panel of analysisPanels) {
      const el = analysisEls[panel.key]
      const res = advancedAnalyses[panel.key].result.value
      if (!el || !res || typeof res !== 'object') continue
      const data = res as Record<string, unknown>
      const keys: Record<string, string[]> = {
        factorExposure: ['bar_chart', 'rolling_exposure'],
        attribution: ['waterfall_chart'],
        roundTrip: ['holding_days_chart', 'pnl_scatter'],
        capacity: ['participation_chart', 'stress_capacity_chart'],
        rolling: ['rolling_sharpe', 'rolling_beta', 'rolling_vol', 'rolling_drawdown']
      }
      const option = keys[panel.key].map((k) => data[k]).find((o) => o && typeof o === 'object')
      if (!option) continue
      const inst = echarts.getInstanceByDom(el) || echarts.init(el)
      inst.setOption(option as Parameters<typeof inst.setOption>[0], true)
      inst.resize()
    }
  })

  // 有结果时懒加载一次，与旧 EvaluationTab 行为一致
  let loaded = false
  watch(
    latestResultComputed,
    (r) => {
      if (!r || loaded) return
      loaded = true
      void Promise.allSettled(analysisPanels.map((p) => advancedAnalyses[p.key].run()))
    },
    { immediate: true }
  )
</script>
