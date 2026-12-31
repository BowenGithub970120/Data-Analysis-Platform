<template>
  <div class="tm-view">
    <div v-if="latestTaskFailureList.length" class="tm-block">
      <div class="tm-block__h"
        ><b>失败明细</b><span>{{ latestTaskFailureList.length }} 条</span></div
      >
      <ul class="tm-fail-list">
        <li v-for="(item, i) in latestTaskFailureList" :key="`${i}-${item}`">{{ item }}</li>
      </ul>
      <p v-if="latestFailureHint" class="tm-fail-hint">{{ latestFailureHint }}</p>
    </div>

    <!-- 4 张指标族卡：只放主 KPI 之外的从指标 -->
    <div class="tm-fam-grid">
      <div v-for="fam in families" :key="fam.name" class="tm-fam">
        <div class="tm-fam__h"
          ><span>{{ fam.name }}</span
          ><span>{{ fam.rows.length }} 项</span></div
        >
        <div v-for="row in fam.rows" :key="row.label" class="tm-fam__row">
          <span>{{ row.label }}</span
          ><b>{{ row.value }}</b>
        </div>
      </div>
    </div>

    <!-- 主图：净值与基准 + 回撤水下区 -->
    <div class="tm-block">
      <div class="tm-block__h">
        <b>净值与回撤</b>
        <span>净值归一至 1.00 · 下方为回撤水下区 · {{ dates.length }} 个交易日</span>
      </div>
      <TerminalChart
        v-if="chartOption"
        :option="chartOption"
        height="360px"
        label="策略净值与基准对比及回撤水下区"
      />
      <div v-else class="tm-empty">暂无净值序列，运行回测后自动填充</div>
    </div>

    <!-- 从图：月度收益热力 -->
    <div class="tm-block">
      <div class="tm-block__h"><b>月度收益热力</b><span>单位 % · 复利 · 涨红跌绿</span></div>
      <div v-if="monthlyReturnRows.length" class="tm-tbl-wrap">
        <table class="tm-tbl tm-heat">
          <thead>
            <tr>
              <th>年份</th>
              <th v-for="m in monthColumns" :key="m.key" class="num">{{ m.label }}</th>
              <th class="num">全年</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(row, i) in monthlyReturnRows" :key="String(row.year ?? i)">
              <td>{{ row.year ?? '—' }}</td>
              <td v-for="m in monthColumns" :key="m.key" class="num">
                <span class="tm-heat__cell" :style="cellStyle(row[m.key])">{{
                  formatPercentCell(row[m.key])
                }}</span>
              </td>
              <td class="num"
                ><b>{{ formatPercentCell(row.annual) }}</b></td
              >
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="tm-empty">暂无月度收益样本</div>
    </div>

    <div v-if="lastRunSummary" class="tm-run-meta">
      <span
        >本次模式 <b>{{ lastRunSummary.mode }}</b></span
      >
      <span
        >标的数量 <b>{{ lastRunSummary.count }}</b></span
      >
      <span
        >平均收益 <b>{{ formatPercent(lastRunSummary.avgReturn) }}</b></span
      >
      <span
        >正收益标的占比 <b>{{ Number(lastRunSummary.winRate).toFixed(1) }}%</b></span
      >
      <span
        >最优标的 <b>{{ lastRunSummary.bestSymbol }}</b></span
      >
      <span
        >最差标的 <b>{{ lastRunSummary.worstSymbol }}</b></span
      >
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, type PropType } from 'vue'
  import { formatPercent } from '@/utils/format'
  import type { EChartsCoreOption } from '@/api/quant/performance'
  import type { TerminalFamily } from '../../composables/useTerminalMetrics'
  import { equityDrawdownOption } from './chartOptions'
  import TerminalChart from './TerminalChart.vue'

  interface MonthColumn {
    key: string
    label: string
  }

  interface MonthlyRow {
    year?: string
    annual?: string | number
    [key: string]: unknown
  }

  interface RunSummary {
    mode: string
    count: number
    avgReturn: number
    winRate: number
    bestSymbol: string
    worstSymbol: string
  }

  const props = defineProps({
    families: {
      type: Array as PropType<TerminalFamily[]>,
      required: true
    },
    dates: {
      type: Array as PropType<string[]>,
      required: true
    },
    equityCurve: {
      type: Array as PropType<number[]>,
      required: true
    },
    benchmarkCurve: {
      type: Array as PropType<number[]>,
      default: () => []
    },
    monthColumns: {
      type: Array as PropType<MonthColumn[]>,
      required: true
    },
    monthlyReturnRows: {
      type: Array as PropType<MonthlyRow[]>,
      required: true
    },
    formatPercentCell: {
      type: Function as PropType<(v: unknown) => string>,
      required: true
    },
    lastRunSummary: {
      type: Object as PropType<RunSummary | null>,
      default: null
    },
    latestTaskFailureList: {
      type: Array as PropType<string[]>,
      default: () => []
    },
    latestFailureHint: {
      type: String,
      default: ''
    }
  })

  const normalize = (curve: number[]): number[] => {
    if (!curve.length) return []
    const base = Number(curve[0])
    if (!Number.isFinite(base) || base === 0) return []
    return curve.map((v) => Number((Number(v) / base).toFixed(4)))
  }

  const drawdownOf = (nav: number[]): number[] => {
    let peak = nav[0] ?? 1
    return nav.map((v) => {
      if (v >= peak) peak = v
      return peak ? Number((v / peak - 1).toFixed(4)) : 0
    })
  }

  const chartOption = computed<EChartsCoreOption | null>(() => {
    const nav = normalize(props.equityCurve)
    if (nav.length < 2) return null
    const benchmark = normalize(props.benchmarkCurve)
    const dates = props.dates.length === nav.length ? props.dates : nav.map((_, i) => String(i + 1))
    return equityDrawdownOption(dates, nav, benchmark, drawdownOf(nav))
  })

  const cellStyle = (value: unknown): Record<string, string> => {
    const n = Number(value)
    if (!Number.isFinite(n)) return {}
    const alpha = 8 + Math.min(48, Math.abs(n) * 100 * 8)
    const color = n >= 0 ? 'var(--el-color-danger)' : 'var(--el-color-success)'
    return { background: `color-mix(in srgb, ${color} ${alpha}%, transparent)` }
  }
</script>
