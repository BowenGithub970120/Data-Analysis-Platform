<template>
  <div class="eval-panel">
    <!-- 空状态 -->
    <QuantEmptyState
      v-if="!hasData"
      icon="ri-line-chart-line"
      title="暂无评价数据"
      description="运行回测后，评价分析结果将显示在此处"
    />

    <template v-else>
      <!-- 仅表格模式（用于折叠区，不渲染 KPI 卡/图表） -->
      <template v-if="showOnlyTable">
        <div class="eval-panel__table">
          <div v-for="row in metricRows" :key="row.key" class="eval-metric-row">
            <div class="eval-metric-row__name">{{ row.name }}</div>
            <div class="eval-metric-row__value">{{ row.display }}</div>
            <div class="eval-metric-row__desc">{{ row.desc }}</div>
          </div>
        </div>
      </template>
      <template v-else>
        <!-- 核心绩效指标卡 -->
        <div class="eval-kpi-grid">
          <div class="eval-kpi-card">
            <div class="kpi-label">年化收益</div>
            <div class="kpi-value" :class="metrics.annualReturn >= 0 ? 'up' : 'down'">
              {{ formatPercent(metrics.annualReturn) }}
            </div>
          </div>
          <div class="eval-kpi-card">
            <div class="kpi-label">夏普比率</div>
            <div
              class="kpi-value"
              :class="metrics.sharpeRatio >= 1 ? 'up' : metrics.sharpeRatio >= 0 ? '' : 'down'"
            >
              {{ metrics.sharpeRatio.toFixed(2) }}
            </div>
          </div>
          <div class="eval-kpi-card">
            <div class="kpi-label">最大回撤</div>
            <div class="kpi-value down">{{ formatPercent(metrics.maxDrawdown) }}</div>
          </div>
          <div class="eval-kpi-card">
            <div class="kpi-label">索提诺比率</div>
            <div class="kpi-value" :class="metrics.sortinoRatio >= 1 ? 'up' : ''">
              {{ metrics.sortinoRatio.toFixed(2) }}
            </div>
          </div>
          <div class="eval-kpi-card">
            <div class="kpi-label">卡玛比率</div>
            <div class="kpi-value">{{ metrics.calmarRatio.toFixed(2) }}</div>
          </div>
          <div class="eval-kpi-card">
            <div class="kpi-label">胜率</div>
            <div class="kpi-value">{{ (metrics.winRate * 100).toFixed(1) }}%</div>
          </div>
          <div class="eval-kpi-card">
            <div class="kpi-label">Alpha</div>
            <div class="kpi-value" :class="metrics.alpha >= 0 ? 'up' : 'down'">
              {{ formatPercent(metrics.alpha) }}
            </div>
          </div>
          <div class="eval-kpi-card">
            <div class="kpi-label">Beta</div>
            <div class="kpi-value">{{ metrics.beta.toFixed(2) }}</div>
          </div>
          <div class="eval-kpi-card eval-kpi-card--accent">
            <div class="kpi-label">波动率</div>
            <div class="kpi-value">{{ formatPercent(metrics.volatility) }}</div>
          </div>
          <div class="eval-kpi-card eval-kpi-card--accent">
            <div class="kpi-label">信息比率</div>
            <div class="kpi-value" :class="metrics.infoRatio >= 0 ? 'up' : 'down'">{{
              metrics.infoRatio.toFixed(2)
            }}</div>
          </div>
          <div class="eval-kpi-card eval-kpi-card--accent">
            <div class="kpi-label">Tail Ratio</div>
            <div class="kpi-value" :class="metrics.tailRatio >= 1 ? 'up' : 'down'">{{
              metrics.tailRatio.toFixed(2)
            }}</div>
          </div>
          <div class="eval-kpi-card eval-kpi-card--accent">
            <div class="kpi-label">Omega Ratio</div>
            <div class="kpi-value" :class="metrics.omegaRatio >= 1 ? 'up' : 'down'">{{
              metrics.omegaRatio.toFixed(2)
            }}</div>
          </div>
        </div>

        <!-- 净值曲线 -->
        <div class="chart-card glass-card">
          <h3 class="chart-title">净值曲线</h3>
          <div ref="equityChartRef" class="chart-container"></div>
        </div>

        <!-- 滚动统计图 -->
        <div class="chart-card glass-card">
          <h3 class="chart-title">滚动收益统计</h3>
          <div ref="rollingChartRef" class="chart-container"></div>
        </div>

        <!-- 回撤分析图（复用 DrawdownChart） -->
        <div class="chart-card glass-card">
          <h3 class="chart-title">回撤分析</h3>
          <div ref="drawdownChartRef" class="chart-container"></div>
        </div>

        <!-- 收益率分布 -->
        <div class="chart-card glass-card">
          <h3 class="chart-title">日收益率分布</h3>
          <div ref="distributionChartRef" class="chart-container"></div>
        </div>

        <!-- 全量绩效指标表 -->
        <div class="glass-card" style="padding: 20px">
          <h3 class="chart-title" style="margin-bottom: 14px">绩效指标详情</h3>
          <el-table :data="metricsTable" stripe size="small">
            <el-table-column prop="name" label="指标" width="160" />
            <el-table-column prop="value" label="值" />
            <el-table-column prop="hint" label="说明" />
          </el-table>
        </div>
      </template>
    </template>
  </div>
</template>

<script setup lang="ts">
  import { getCssVar } from '@/utils/ui/colors'

  import { ref, computed, watch, onMounted, onBeforeUnmount, nextTick } from 'vue'
  import { echarts } from '@/plugins/echarts'
  import { useQuantSharedStore } from '@/store/modules/quant-shared'
  import QuantEmptyState from './QuantEmptyState.vue'
  import { formatPercent } from '@/utils/format'

  defineOptions({ name: 'EvalMetricsPanel' })

  withDefaults(defineProps<{ embedded?: boolean; showOnlyTable?: boolean }>(), {
    embedded: false,
    showOnlyTable: false
  })

  const sharedStore = useQuantSharedStore()

  // 从 Store 注入最新回测结果
  const lastResult = computed(() => sharedStore.lastBacktestResult)

  const hasData = computed(
    () =>
      !!lastResult.value &&
      (Array.isArray(lastResult.value.returns) && lastResult.value.returns.length > 0
        ? true
        : Array.isArray(lastResult.value.equityCurve) && lastResult.value.equityCurve.length > 0)
  )

  interface KlineItem {
    date?: string
    time?: string
  }

  const normalizedTimestamps = computed(() => {
    const result = lastResult.value
    if (!result) return [] as string[]
    if (Array.isArray(result.timestamps) && result.timestamps.length) return result.timestamps
    const summary = (result.summary ?? {}) as Record<string, unknown>
    if (Array.isArray(summary.kline)) {
      return (summary.kline as KlineItem[])
        .map((item: KlineItem) => String(item.date ?? item.time ?? ''))
        .filter(Boolean)
    }
    const meta = (result.meta ?? {}) as Record<string, unknown>
    if (Array.isArray(meta.kline)) {
      return (meta.kline as KlineItem[])
        .map((item: KlineItem) => String(item.date ?? item.time ?? ''))
        .filter(Boolean)
    }
    return [] as string[]
  })

  const safeNumber = (value: unknown, fallback = 0) =>
    Number.isFinite(Number(value)) ? Number(value) : fallback

  const metrics = computed(() => {
    const r = lastResult.value
    if (!r) {
      return {
        totalReturn: 0,
        annualReturn: 0,
        maxDrawdown: 0,
        sharpeRatio: 0,
        sortinoRatio: 0,
        calmarRatio: 0,
        winRate: 0,
        profitLossRatio: 0,
        volatility: 0,
        alpha: 0,
        beta: 0,
        infoRatio: 0,
        tailRatio: 0,
        omegaRatio: 0
      }
    }

    const returns = Array.isArray(r.returns) ? r.returns : []
    const mean = returns.length
      ? returns.reduce((sum, value) => sum + value, 0) / returns.length
      : 0
    const downside = returns.filter((value) => value < 0)
    const downsideStd = downside.length
      ? Math.sqrt(downside.reduce((sum, value) => sum + value ** 2, 0) / downside.length) *
        Math.sqrt(252)
      : 0
    const variance = returns.length
      ? returns.reduce((sum, value) => sum + (value - mean) ** 2, 0) / returns.length
      : 0
    const derivedVolatility = Math.sqrt(variance * 252)
    const derivedSortino =
      downsideStd > 0 ? Number(r.annualReturn || 0) / downsideStd : Number(r.sortinoRatio || 0)
    const gains = returns.filter((value) => value > 0).reduce((sum, value) => sum + value, 0)
    const losses = Math.abs(
      returns.filter((value) => value < 0).reduce((sum, value) => sum + value, 0)
    )
    const derivedOmega = losses > 0 ? gains / losses : gains > 0 ? gains : 0
    const sorted = [...returns].sort((a, b) => a - b)
    const p95 = sorted.length ? sorted[Math.floor(sorted.length * 0.95)] || 0 : 0
    const p05 = sorted.length ? Math.abs(sorted[Math.floor(sorted.length * 0.05)] || 0) : 0
    const derivedTailRatio = p05 ? p95 / p05 : 0

    return {
      totalReturn: safeNumber(r.totalReturn),
      annualReturn: safeNumber(r.annualReturn),
      maxDrawdown: safeNumber(r.maxDrawdown),
      sharpeRatio: safeNumber(r.sharpeRatio),
      sortinoRatio: safeNumber(r.sortinoRatio ?? derivedSortino),
      calmarRatio: safeNumber(r.calmarRatio),
      winRate: safeNumber(r.winRate),
      profitLossRatio: safeNumber(r.profitLossRatio),
      volatility: safeNumber(r.volatility ?? derivedVolatility),
      alpha: safeNumber(r.alpha),
      beta: safeNumber(r.beta),
      infoRatio: safeNumber(r.infoRatio),
      tailRatio: safeNumber(r.tailRatio ?? derivedTailRatio),
      omegaRatio: safeNumber(r.omegaRatio ?? derivedOmega)
    }
  })

  const metricsTable = computed(() => {
    const m = metrics.value
    return [
      { name: '总收益率', value: formatPercent(m.totalReturn), hint: '策略运行期间总收益' },
      { name: '年化收益率', value: formatPercent(m.annualReturn), hint: '年化后的平均收益' },
      { name: '夏普比率', value: m.sharpeRatio.toFixed(3), hint: '风险调整后收益，>1 为优秀' },
      { name: '索提诺比率', value: m.sortinoRatio.toFixed(3), hint: '仅考虑下行风险' },
      { name: '卡玛比率', value: m.calmarRatio.toFixed(3), hint: '年化收益/最大回撤，>2 为优秀' },
      { name: '最大回撤', value: formatPercent(m.maxDrawdown), hint: '历史最大亏损幅度' },
      { name: '波动率', value: formatPercent(m.volatility), hint: '日收益标准差年化' },
      { name: 'Alpha', value: formatPercent(m.alpha), hint: '超额收益' },
      { name: 'Beta', value: m.beta.toFixed(3), hint: '市场敏感度' },
      { name: '信息比率', value: m.infoRatio.toFixed(3), hint: '超额收益/跟踪误差' },
      { name: 'Tail Ratio', value: m.tailRatio.toFixed(3), hint: '右尾收益相对左尾风险' },
      { name: 'Omega Ratio', value: m.omegaRatio.toFixed(3), hint: '正收益总和 / 负收益总和' },
      { name: '胜率', value: (m.winRate * 100).toFixed(1) + '%', hint: '盈利交易占比' },
      { name: '盈亏比', value: m.profitLossRatio.toFixed(3), hint: '平均盈利/平均亏损' }
    ]
  })

  // 折叠区表格行（复用 metricsTable 数据）
  const metricRows = computed(() =>
    metricsTable.value.map((row, i) => ({
      key: i,
      name: row.name,
      display: row.value,
      desc: row.hint
    }))
  )

  // 图表 Ref
  const equityChartRef = ref<HTMLElement>()
  const rollingChartRef = ref<HTMLElement>()
  const drawdownChartRef = ref<HTMLElement>()
  const distributionChartRef = ref<HTMLElement>()

  let equityChart: echarts.ECharts | null = null
  let rollingChart: echarts.ECharts | null = null
  let drawdownChart: echarts.ECharts | null = null
  let distributionChart: echarts.ECharts | null = null

  const getChartBaseOption = () => ({
    backgroundColor: 'transparent',
    textStyle: { color: '#94a3b8', fontSize: 12 },
    tooltip: {
      trigger: 'axis',
      backgroundColor: 'rgba(30,41,59,0.95)',
      borderColor: 'rgba(71,85,105,0.5)',
      textStyle: { color: '#e2e8f0' }
    },
    grid: { left: '8%', right: '8%', bottom: '15%', top: '10%', containLabel: true }
  })

  const buildZoomOptions = () => [
    { type: 'inside', start: 0, end: 100, zoomOnMouseWheel: true, moveOnMouseMove: true },
    { type: 'slider', start: 0, end: 100, height: 22, bottom: 8 }
  ]

  const renderEquityChart = () => {
    if (!equityChartRef.value || !hasData.value) return
    if (equityChart) {
      equityChart.dispose()
    }
    equityChart = echarts.init(equityChartRef.value)

    const timestamps = normalizedTimestamps.value
    const equity =
      Array.isArray(lastResult.value!.equityCurve) && lastResult.value!.equityCurve.length
        ? lastResult.value!.equityCurve
        : Array.isArray(lastResult.value!.returns)
          ? lastResult.value!.returns
          : []

    equityChart.setOption({
      ...getChartBaseOption(),
      xAxis: {
        type: 'category',
        data: timestamps,
        axisLabel: { color: '#64748b' },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        scale: true,
        axisLabel: { formatter: (v: number) => v.toFixed(2), color: '#64748b' }
      },
      series: [
        {
          type: 'line',
          data: equity,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: getCssVar('--art-info') || '#3b82f6', width: 2 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(59,130,246,0.3)' },
              { offset: 1, color: 'rgba(59,130,246,0.02)' }
            ])
          }
        }
      ],
      dataZoom: buildZoomOptions()
    })
  }

  const renderDrawdownChart = () => {
    if (!drawdownChartRef.value || !hasData.value) return
    if (drawdownChart) {
      drawdownChart.dispose()
    }
    drawdownChart = echarts.init(drawdownChartRef.value)

    const timestamps = normalizedTimestamps.value
    const equity = lastResult.value!.equityCurve || []

    // 计算回撤
    const drawdowns: number[] = []
    let peak = equity[0] || 0
    for (const v of equity) {
      if (v > peak) peak = v
      drawdowns.push(peak > 0 ? ((v - peak) / peak) * 100 : 0)
    }

    drawdownChart.setOption({
      ...getChartBaseOption(),
      xAxis: {
        type: 'category',
        data: timestamps,
        axisLabel: { color: '#64748b' },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        min: (value: { min: number }) => Math.min(value.min, 0),
        max: 0,
        axisLabel: { formatter: (v: number) => `${v.toFixed(1)}%`, color: '#64748b' }
      },
      series: [
        {
          type: 'line',
          data: drawdowns,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: getCssVar('--art-error') || '#ef4444', width: 1.5 },
          areaStyle: {
            color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
              { offset: 0, color: 'rgba(239,68,68,0.4)' },
              { offset: 1, color: 'rgba(239,68,68,0.02)' }
            ])
          }
        }
      ],
      dataZoom: buildZoomOptions()
    })
  }

  const renderRollingChart = () => {
    if (!rollingChartRef.value || !hasData.value) return
    if (rollingChart) {
      rollingChart.dispose()
    }
    rollingChart = echarts.init(rollingChartRef.value)

    const returns = lastResult.value!.returns || []
    const window = Math.max(20, Math.floor(returns.length / 10))
    const rolling: number[] = []
    for (let i = 0; i < returns.length; i++) {
      if (i < window - 1) {
        rolling.push(0)
        continue
      }
      const slice = returns.slice(i - window + 1, i + 1)
      const mean = slice.reduce((a, b) => a + b, 0) / slice.length
      rolling.push(mean * window)
    }
    const timestamps = normalizedTimestamps.value

    rollingChart.setOption({
      ...getChartBaseOption(),
      xAxis: {
        type: 'category',
        data: timestamps,
        axisLabel: { color: '#64748b' },
        splitLine: { show: false }
      },
      yAxis: {
        type: 'value',
        axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(1)}%`, color: '#64748b' }
      },
      series: [
        {
          type: 'line',
          data: rolling,
          smooth: true,
          symbol: 'none',
          lineStyle: { color: getCssVar('--chart-4') || '#8b5cf6', width: 1.5 }
        }
      ],
      dataZoom: buildZoomOptions()
    })
  }

  const renderDistributionChart = () => {
    if (!distributionChartRef.value || !hasData.value) return
    if (distributionChart) {
      distributionChart.dispose()
    }
    distributionChart = echarts.init(distributionChartRef.value)

    const returns = lastResult.value!.returns || []
    const bins = 30
    const min = Math.min(...returns)
    const max = Math.max(...returns)
    const range = max - min
    const step = range === 0 ? 1 : range / bins
    const hist = new Array(bins).fill(0)
    for (const r of returns) {
      const idx = Math.min(bins - 1, Math.floor((r - min) / step))
      hist[idx]++
    }
    const labels = hist.map((_, i) => (min + (i + 0.5) * step).toFixed(4))
    const colors = labels.map((v) =>
      parseFloat(v) >= 0 ? 'var(--art-error)' : 'var(--art-success)'
    )

    distributionChart.setOption({
      ...getChartBaseOption(),
      xAxis: { type: 'category', data: labels, axisLabel: { rotate: 45, color: '#64748b' } },
      yAxis: { type: 'value', axisLabel: { color: '#64748b' } },
      series: [
        {
          type: 'bar',
          data: hist.map((v, i) => ({ value: v, itemStyle: { color: colors[i] } }))
        }
      ]
    })
  }

  const renderAll = () => {
    nextTick(() => {
      renderEquityChart()
      renderDrawdownChart()
      renderRollingChart()
      renderDistributionChart()
    })
  }

  const handleResize = () => {
    equityChart?.resize()
    rollingChart?.resize()
    drawdownChart?.resize()
    distributionChart?.resize()
  }

  watch(
    lastResult,
    () => {
      if (hasData.value) renderAll()
    },
    { deep: true }
  )

  onMounted(() => {
    if (hasData.value) renderAll()
    window.addEventListener('resize', handleResize)
  })

  onBeforeUnmount(() => {
    equityChart?.dispose()
    rollingChart?.dispose()
    drawdownChart?.dispose()
    distributionChart?.dispose()
    window.removeEventListener('resize', handleResize)
  })
</script>

<style scoped lang="scss">
  /* ============================================================
     评价指标面板 - 全局主题统一配色
     完全对齐项目 design system，支持主题切换
     ============================================================ */
  .eval-panel {
    display: flex;
    flex-direction: column;
    gap: 16px;

    /* 使用项目全局主题变量 */
    --eval-ink: var(--art-gray-900);
    --eval-soft: var(--art-gray-600);
    --eval-line: var(--art-card-border);
    --eval-surface: var(--default-box-color);
    --eval-display-font: 'Bahnschrift', 'Aptos Display', 'Segoe UI', sans-serif;
    --eval-body-font: 'Aptos', 'Segoe UI', sans-serif;
  }

  .eval-kpi-grid {
    display: grid;
    grid-template-columns: repeat(6, minmax(0, 1fr));
    gap: 12px;
  }

  .eval-kpi-card {
    position: relative;
    min-height: 116px;
    padding: 16px;
    overflow: hidden;
    text-align: left;
    background: var(--default-box-color);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);
    transition: all 0.2s cubic-bezier(0.4, 0, 0.2, 1);

    &::before {
      position: absolute;
      inset: 0 auto 0 0;
      width: 4px;
      content: '';
      background: linear-gradient(
        180deg,
        var(--theme-color),
        color-mix(in srgb, var(--theme-color) 20%, transparent)
      );
    }

    &:hover {
      border-color: color-mix(in srgb, var(--theme-color) 30%, transparent);
      box-shadow: var(--shadow-md);
      transform: translateY(-2px);
    }

    .kpi-label {
      margin-bottom: 10px;
      font-size: 11px;
      font-weight: 700;
      line-height: 1.45;
      color: var(--art-gray-500);
      text-transform: uppercase;
      letter-spacing: 0.06em;
    }

    .kpi-value {
      font-family: var(--eval-display-font);
      font-size: 24px;
      font-weight: 800;
      line-height: 1.06;
      color: var(--art-gray-900);
      letter-spacing: -0.03em;

      &.up {
        color: var(--art-error); // A股红涨
      }

      &.down {
        color: var(--art-success); // A股绿跌
      }
    }
  }

  .chart-card {
    padding: 20px;
    background: var(--default-box-color);
    border: 1px solid var(--art-card-border);
    border-radius: var(--radius-lg);
    box-shadow: var(--shadow-xs);
  }

  .chart-title {
    margin: 0 0 16px;
    font-family: var(--eval-body-font);
    font-size: 15px;
    font-weight: 700;
    color: var(--art-gray-900);
    letter-spacing: 0.02em;
  }

  .chart-container {
    height: 260px;
    overflow: visible;
  }

  @media (width <= 1800px) {
    .eval-kpi-grid {
      grid-template-columns: repeat(5, 1fr);
    }
  }

  @media (max-width: $breakpoint-wide) {
    .eval-kpi-grid {
      grid-template-columns: repeat(3, 1fr);
    }
  }

  @media (max-width: ($breakpoint-md - 1px)) {
    .eval-kpi-grid {
      grid-template-columns: repeat(2, 1fr);
    }
  }

  @media (max-width: ($breakpoint-sm - 1px)) {
    .eval-kpi-grid {
      grid-template-columns: 1fr;
    }
  }

  .eval-kpi-card--accent {
    background: color-mix(in srgb, var(--el-color-success-light-9) 50%, var(--default-box-color));
    border-color: color-mix(in srgb, var(--el-color-success) 20%, var(--art-card-border));
  }

  /* 暗黑主题适配 */
  :global(html.dark) .eval-kpi-card {
    background: var(--default-box-color);
    border-color: var(--art-card-border);
    box-shadow: var(--shadow-md);
  }

  :global(html.dark) .eval-kpi-card:hover {
    border-color: color-mix(in srgb, var(--theme-color) 40%, transparent);
  }

  :global(html.dark) .eval-kpi-card .kpi-label {
    color: var(--art-gray-400);
  }

  :global(html.dark) .eval-kpi-card .kpi-value {
    color: var(--art-gray-100);
  }

  :global(html.dark) .chart-card {
    background: var(--default-box-color);
    border-color: var(--art-card-border);
    box-shadow: var(--shadow-md);
  }

  :global(html.dark) .chart-title {
    color: var(--art-gray-100);
  }
</style>
