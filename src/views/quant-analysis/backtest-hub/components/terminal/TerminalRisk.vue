<template>
  <div class="tm-view">
    <!-- 6 项交易指标条（不与总览 4 个主 KPI 重复） -->
    <div v-if="tradeBar.length" class="tm-kpi-band tm-kpi-band--6">
      <div v-for="item in tradeBar" :key="item.label" class="tm-kpi tm-kpi--sm">
        <div class="tm-kpi__label"
          ><span>{{ item.label }}</span></div
        >
        <div class="tm-kpi__value">{{ item.value }}</div>
      </div>
    </div>

    <div class="tm-grid-2">
      <div class="tm-block">
        <div class="tm-block__h">
          <b>回撤区间 Top 5</b><span>按幅度排序 · 共 {{ drawdownPeriods.length }} 段</span>
        </div>
        <div v-if="drawdownPeriods.length" class="tm-tbl-wrap">
          <table class="tm-tbl">
            <thead>
              <tr>
                <th class="num">#</th><th>峰值日</th><th>谷底日</th><th>修复日</th>
                <th class="num">回撤</th><th class="num">持续天数</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(d, i) in drawdownPeriods.slice(0, 5)" :key="i">
                <td class="num">{{ d.rank ?? i + 1 }}</td>
                <td>{{ d.start }}</td
                ><td>{{ d.valley }}</td
                ><td>{{ d.recovery || '—' }}</td>
                <td class="num is-down">{{ formatPercent(Number(d.drawdown)) }}</td>
                <td class="num">{{ d.duration }}</td>
              </tr>
            </tbody>
          </table>
        </div>
        <div v-else class="tm-empty">暂无回撤区间样本</div>
      </div>

      <div class="tm-block">
        <div class="tm-block__h">
          <b>日收益分布</b>
          <span
            >{{ returns.length }} 个交易日 · 24 桶{{
              var95 !== null ? ` · VaR95 ${(var95 * 100).toFixed(2)}%` : ''
            }}</span
          >
        </div>
        <TerminalChart :option="returnHistOption" height="220px" label="日收益分布直方图" />
      </div>
    </div>

    <div class="tm-grid-2">
      <div class="tm-block">
        <div class="tm-block__h"
          ><b>单笔盈亏分布</b><span>{{ closedTrades.length }} 个已平仓回合</span></div
        >
        <TerminalChart :option="pnlHistOption" height="210px" label="单笔盈亏分布" />
      </div>
      <div class="tm-block">
        <div class="tm-block__h"
          ><b>持仓天数分布</b><span>平均 {{ avgHold.toFixed(1) }} 日</span></div
        >
        <TerminalChart :option="holdHistOption" height="210px" label="持仓天数分布" />
      </div>
    </div>

    <!-- 标的 K 线与交易信号（原总览能力迁移至此，不丢失出口） -->
    <div
      v-if="visualizationSeries.klineData && visualizationSeries.klineData.length"
      class="tm-block"
    >
      <div class="tm-block__h"><b>标的 K 线与交易信号</b><span>策略信号 / 资金曲线</span></div>
      <TradeSignalChart :kline="tradeSignalKline" :trades="tradeSignalTrades" />
    </div>

    <div class="tm-block">
      <div class="tm-block__h">
        <b>交易明细</b><span>{{ trades.length }} 笔委托 · {{ closedTrades.length }} 个回合</span>
      </div>
      <div v-if="trades.length" class="tm-tbl-wrap">
        <table class="tm-tbl">
          <thead>
            <tr>
              <th>日期</th><th>方向</th><th class="num">成交价</th><th class="num">数量</th>
              <th class="num">金额</th><th class="num">佣金</th><th class="num">盈亏</th>
              <th class="num">收益率</th><th class="num">持仓天数</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="(t, i) in trades.slice(0, 50)" :key="`${t.date}-${i}`">
              <td>{{ t.date }}</td>
              <td :class="t.side === 'sell' ? 'is-down' : 'is-up'">{{
                t.side === 'sell' ? '卖出' : '买入'
              }}</td>
              <td class="num">{{ Number(t.price).toFixed(2) }}</td>
              <td class="num">{{ t.volume }}</td>
              <td class="num">{{ Number(t.amount).toFixed(2) }}</td>
              <td class="num">{{ Number(t.commission).toFixed(2) }}</td>
              <td class="num" :class="t.pnl >= 0 ? 'is-up' : 'is-down'">
                {{
                  t.side === 'sell' ? `${t.pnl >= 0 ? '+' : ''}${Number(t.pnl).toFixed(2)}` : '—'
                }}
              </td>
              <td class="num" :class="t.pnl_rate >= 0 ? 'is-up' : 'is-down'">
                {{ t.side === 'sell' ? formatPercent(Number(t.pnl_rate)) : '—' }}
              </td>
              <td class="num">{{ t.holding_days ?? '—' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
      <div v-else class="tm-empty">暂无成交明细</div>
    </div>
  </div>
</template>

<script setup lang="ts">
  import { computed, type PropType } from 'vue'
  import type { Trade } from '@/api/quant/backtrader'
  import type { EChartsCoreOption } from '@/api/quant/performance'
  import TradeSignalChart from '@/components/quant-analysis/TradeSignalChart.vue'
  import { chartColors, histogramOption } from './chartOptions'
  import TerminalChart from './TerminalChart.vue'

  interface DrawdownPeriod {
    rank?: number
    start: string
    valley: string
    recovery?: string
    drawdown: number
    duration: number
  }

  const props = defineProps({
    returns: { type: Array as PropType<number[]>, required: true },
    trades: { type: Array as PropType<Trade[]>, required: true },
    drawdownPeriods: { type: Array as PropType<DrawdownPeriod[]>, default: () => [] },
    formatPercent: { type: Function as PropType<(v: number) => string>, required: true },
    visualizationSeries: {
      type: Object as PropType<{ klineData?: unknown[] }>,
      default: () => ({})
    },
    tradeSignalKline: {
      type: Array as PropType<
        Array<{ date: string; open: number; close: number; low: number; high: number }>
      >,
      default: () => []
    },
    tradeSignalTrades: {
      type: Array as PropType<Array<{ date?: string; side?: string; price?: number }>>,
      default: () => []
    }
  })

  const closedTrades = computed(() =>
    props.trades.filter((t) => t.side === 'sell' && Number.isFinite(Number(t.pnl)))
  )

  const avgHold = computed(() => {
    const vals = closedTrades.value
      .map((t) => Number(t.holding_days))
      .filter((v) => Number.isFinite(v) && v > 0)
    return vals.length ? vals.reduce((s, v) => s + v, 0) / vals.length : 0
  })

  const var95 = computed<number | null>(() => {
    const sorted = [...props.returns].sort((a, b) => a - b)
    return sorted.length >= 20 ? Math.abs(sorted[Math.floor(sorted.length * 0.05)]) : null
  })

  const tradeBar = computed(() => {
    const closed = closedTrades.value
    const wins = closed.filter((t) => Number(t.pnl) > 0)
    const losses = closed.filter((t) => Number(t.pnl) < 0)
    const avgWin = wins.length ? wins.reduce((s, t) => s + Number(t.pnl), 0) / wins.length : 0
    const avgLoss = losses.length
      ? Math.abs(losses.reduce((s, t) => s + Number(t.pnl), 0) / losses.length)
      : 0
    let streak = 0
    let maxStreak = 0
    for (const t of closed) {
      if (Number(t.pnl) < 0) {
        streak += 1
        maxStreak = Math.max(maxStreak, streak)
      } else streak = 0
    }
    const commission = props.trades.reduce((s, t) => s + (Number(t.commission) || 0), 0)
    return [
      { label: '交易回合', value: `${closed.length} 笔` },
      {
        label: '胜率',
        value: closed.length ? `${((wins.length / closed.length) * 100).toFixed(1)}%` : 'N/A'
      },
      { label: '盈亏比', value: avgLoss ? (avgWin / avgLoss).toFixed(2) : 'N/A' },
      { label: '平均持仓', value: `${avgHold.value.toFixed(1)} 日` },
      { label: '最大连亏', value: `${maxStreak} 笔` },
      {
        label: '佣金合计',
        value: `¥${commission.toLocaleString('zh-CN', { maximumFractionDigits: 0 })}`
      }
    ]
  })

  const COLORS = chartColors()
  const UP = COLORS.up
  const DOWN = COLORS.down
  const PRIMARY = COLORS.primary

  function histogram(
    values: number[],
    buckets: number,
    min: number,
    max: number,
    colors: (from: number) => string
  ) {
    const labels: string[] = []
    const counts: number[] = []
    const barColors: string[] = []
    const width = (max - min) / buckets || 1
    for (let i = 0; i < buckets; i += 1) {
      const from = min + i * width
      const to = from + width
      labels.push(String(from))
      counts.push(values.filter((v) => v >= from && (i === buckets - 1 ? v <= to : v < to)).length)
      barColors.push(colors(from))
    }
    return { labels, counts, barColors }
  }

  const returnHistOption = computed<EChartsCoreOption>(() => {
    const h = histogram(props.returns, 24, -0.05, 0.05, (from) => (from >= 0 ? UP : DOWN))
    const idx =
      var95.value !== null
        ? Math.max(0, Math.min(23, Math.floor(((-var95.value + 0.05) / 0.1) * 24)))
        : undefined
    return histogramOption(
      h.labels.map((v) => `${(Number(v) * 100).toFixed(1)}`),
      h.counts,
      h.barColors,
      '日收益分布',
      idx !== undefined
        ? { index: idx, text: `VaR95 ${((var95.value ?? 0) * 100).toFixed(2)}%` }
        : undefined
    )
  })

  const pnlHistOption = computed<EChartsCoreOption>(() => {
    const vals = closedTrades.value.map((t) => Number(t.pnl))
    const min = vals.length ? Math.min(...vals) : 0
    const max = vals.length ? Math.max(...vals) : 1
    const h = histogram(vals, 14, min, max || 1, (from) => (from >= 0 ? UP : DOWN))
    return histogramOption(
      h.labels.map((v) => `${(Number(v) / 1000).toFixed(0)}k`),
      h.counts,
      h.barColors,
      '单笔盈亏分布'
    )
  })

  const holdHistOption = computed<EChartsCoreOption>(() => {
    const vals = closedTrades.value
      .map((t) => Number(t.holding_days))
      .filter((v) => Number.isFinite(v) && v > 0)
    const max = vals.length ? Math.max(...vals) : 1
    const h = histogram(
      vals,
      Math.min(12, Math.max(4, Math.round(max))),
      0,
      Math.max(4, max),
      () => PRIMARY
    )
    return histogramOption(h.labels, h.counts, h.barColors, '持仓天数分布')
  })
</script>
