<template>
  <div class="pane-stack">
    <!-- KPI 四指标 -->
    <div class="kpi-row">
      <div class="kpi is-accent">
        <span class="kpi__key">目标月预测总量</span>
        <span class="kpi__value">{{ formatInteger(totalForecast) }}<u>吨</u></span>
        <s :class="forecastDelta >= 0 ? 'is-pos' : 'is-neg'">
          较上期预测 {{ forecastDelta >= 0 ? '+' : '−' }}{{ formatPercent(Math.abs(changeRatio)) }}
        </s>
      </div>
      <div class="kpi">
        <span class="kpi__key">{{ intervalConfidenceText }} 置信区间</span>
        <span class="kpi__value">{{ intervalShortText }}<u>千吨</u></span>
        <s>{{ intervalWidthText }}</s>
      </div>
      <div class="kpi">
        <span class="kpi__key">历史回测精度</span>
        <span class="kpi__value">{{ formatPercent(backtestMape) }}<u>MAPE</u></span>
        <s>{{ accuracyNarrative }}</s>
      </div>
      <div class="kpi">
        <span class="kpi__key">分国建模覆盖</span>
        <span class="kpi__value"
          >{{ bottomUpSuccessCount }}/{{ bottomUpTotalCountries }}<u>国</u></span
        >
        <s :class="weakCountryCount > 0 ? 'is-neg' : ''">{{ coverageNarrative }}</s>
      </div>
    </div>

    <div class="grid-2">
      <!-- 主图 -->
      <section class="panel">
        <div class="panel-head">
          <div class="panel-head__title">
            <strong>实际进口量与预测走势</strong>
            <span>柱线分界处为预测起点；点击图例可隐藏单国序列</span>
          </div>
          <div class="panel-head__tools">
            <span class="model-tag">{{ store.summary?.selected_model || '—' }}</span>
          </div>
        </div>
        <div class="panel-body">
          <ChartErrorBoundary chart-name="进口量预测走势">
            <div ref="chartRef" class="chart-stage chart-stage--main"></div>
          </ChartErrorBoundary>
        </div>
      </section>

      <!-- 国别贡献 -->
      <section class="panel">
        <div class="panel-head">
          <div class="panel-head__title">
            <strong>国别贡献</strong>
            <span>目标月各国预测值与占比</span>
          </div>
        </div>
        <div class="panel-body">
          <div class="contrib">
            <div v-for="item in topContributions" :key="item.key" class="contrib-item">
              <div class="contrib-item__top">
                <em>{{ item.label }}</em>
                <span>{{ item.share.toFixed(1) }}%</span>
                <strong>{{ formatInteger(item.value) }}</strong>
              </div>
              <div class="bar">
                <i :style="{ width: `${Math.max(item.share, 0)}%` }"></i>
              </div>
            </div>
            <div v-if="!topContributions.length" class="notice">
              <span>分国预测结果待返回，请先完成分国模型训练。</span>
            </div>
          </div>
          <div class="contrib-foot">
            <span>前 3 国集中度</span>
            <span class="num">{{ formatPercent(top3Share) }}</span>
          </div>
        </div>
      </section>
    </div>

    <!-- 三种口径对照 -->
    <section class="panel">
      <div class="panel-head">
        <div class="panel-head__title">
          <strong>三种口径对照</strong>
          <span>Bottom-Up 聚合、Top-Down 独立建模与层次调和结果同屏对齐</span>
        </div>
      </div>
      <div class="panel-body panel-body--tight">
        <div class="caliber">
          <div class="caliber__cell">
            <span class="caliber__key">Bottom-Up 聚合</span>
            <span class="caliber__value">{{ formatInteger(bottomUpTotal) }}</span>
          </div>
          <div class="caliber__cell">
            <span class="caliber__key">Top-Down 独立预测</span>
            <span class="caliber__value">{{ formatInteger(topDownTotal) }}</span>
          </div>
          <div class="caliber__cell" :class="{ 'is-pick': reconciledTotal !== null }">
            <span class="caliber__key">{{
              reconciledTotal !== null ? `${algorithmLabel}（对外口径）` : '层次调和'
            }}</span>
            <span class="caliber__value">{{
              formatInteger(reconciledTotal ?? bottomUpTotal)
            }}</span>
          </div>
          <div class="caliber__note">
            <span v-if="buTdDiffPct === null"
              >Top-Down 基准未参与本次训练，对外采用 Bottom-Up 聚合值。</span
            >
            <span v-else
              >BU 与 TD 偏差
              <em>{{ buTdDiffPct >= 0 ? '+' : '−' }}{{ Math.abs(buTdDiffPct).toFixed(1) }}%</em>，{{
                Math.abs(buTdDiffPct) <= 5 ? '在 5% 容差内' : '已超出 5% 容差，建议复核分国模型'
              }}。</span
            >
          </div>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, onMounted, watch } from 'vue'
  import { useChart } from '@/composables'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { RECONCILIATION_ALGORITHMS } from '../composables/useInsightState'
  import { buildCombinedChartOption } from '../composables/charts/useCombinedChart'
  import ChartErrorBoundary from './ChartErrorBoundary.vue'

  const store = useMarketInsightStore()
  const {
    formatDecimal,
    formatInteger,
    formatPercent,
    formatMonthAxis,
    normalizeMonthText,
    buildMonthRangeFromList
  } = useInsightFormatters()

  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: () => Math.max(1, store.forecastHorizon || 1)
  })
  const {
    countryForecastRanking,
    bottomUpSuccessCount,
    bottomUpTotalCountries,
    forecastDelta,
    absoluteForecastChangeRatio,
    accuracyNarrative
  } = computedResults

  // ── KPI ───────────────────────────────────────────────────────
  const totalForecast = computed(() => {
    const reconciled = store.reconciliationResults?.[store.reconciliationAlgorithm]
    if (reconciled?.status === 'success') return Number(reconciled.reconciled_total)
    return Number(store.summary?.total_forecast || 0)
  })
  const changeRatio = computed(() => absoluteForecastChangeRatio.value)
  const backtestMape = computed(
    () =>
      store.summary?.selected_model_metrics.mape ?? store.summary?.quality?.backtest_mape ?? null
  )
  const weakCountryCount = computed(
    () =>
      Object.values(store.countryModelDetailMap).filter(
        (item) => item.backtest_mape != null && item.backtest_mape > 15
      ).length
  )
  const coverageNarrative = computed(() =>
    weakCountryCount.value > 0
      ? `${weakCountryCount.value} 国 MAPE > 15%，见模型诊断`
      : '各国 MAPE 均在 15% 以内'
  )

  const intervalConfidenceText = computed(() => {
    const level = store.forecastInterval?.confidence_level
    return level ? `${Math.round(level * 100)}%` : '预测'
  })
  const intervalShortText = computed(() => {
    const interval = store.forecastInterval
    if (!interval) return '—'
    return `${(interval.lower_bound / 1000).toFixed(1)} ~ ${(interval.upper_bound / 1000).toFixed(1)}`
  })
  const intervalWidthText = computed(() => {
    const interval = store.forecastInterval
    if (!interval || !interval.point_forecast) return '区间数据待返回'
    const halfWidth =
      ((interval.upper_bound - interval.lower_bound) / 2 / interval.point_forecast) * 100
    return `相对区间宽度 ±${halfWidth.toFixed(1)}%`
  })

  // ── 国别贡献 ──────────────────────────────────────────────────
  const topContributions = computed(() => countryForecastRanking.value.slice(0, 6))
  const top3Share = computed(() =>
    countryForecastRanking.value
      .slice(0, 3)
      .reduce((sum, item) => sum + (Number.isFinite(item.share) ? item.share : 0), 0)
  )

  // ── 三口径 ────────────────────────────────────────────────────
  const bottomUpTotal = computed(() => store.bottomUpTotalForecast ?? null)
  const topDownTotal = computed(() => store.topDownTotalForecast ?? null)
  const activeReconciliation = computed(
    () => store.reconciliationResults?.[store.reconciliationAlgorithm] ?? null
  )
  const reconciledTotal = computed(() => {
    const result = activeReconciliation.value
    return result?.status === 'success' ? Number(result.reconciled_total) : null
  })
  const algorithmLabel = computed(
    () => RECONCILIATION_ALGORITHMS[store.reconciliationAlgorithm]?.label || '层次调和'
  )
  const buTdDiffPct = computed(() => {
    const bu = bottomUpTotal.value
    const td = topDownTotal.value
    if (!bu || !td) return null
    return ((bu - td) / td) * 100
  })

  // ── 主图（自持实例）───────────────────────────────────────────
  const {
    chartRef,
    initChart,
    updateChart,
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getTooltipStyle,
    getLegendStyle,
    getGridWithLegend
  } = useChart()

  const chartHelpers = {
    getAxisLineStyle,
    getAxisLabelStyle,
    getAxisTickStyle,
    getSplitLineStyle,
    getTooltipStyle,
    getLegendStyle,
    getGridWithLegend
  }

  const monthRange = computed(() => {
    const all = new Set<string>()
    store.totalSeriesRows.forEach((row) => all.add(row.month))
    store.countryStructureRows.forEach((row) => all.add(row.month))
    store.forecastTimelineRows.forEach((row) => all.add(row.month))
    return buildMonthRangeFromList(Array.from(all))
  })

  const chartFormatters = {
    formatDecimal,
    formatMonthAxis,
    normalizeMonthText: (month: string) => normalizeMonthText(month) ?? month,
    buildMonthRangeFromList
  }

  const buildOption = () =>
    buildCombinedChartOption(store, { dualChartMonths: monthRange }, chartFormatters, chartHelpers)

  onMounted(async () => {
    await nextTick()
    initChart(buildOption(), monthRange.value.length === 0)
  })

  watch(
    () => monthRange.value.length,
    async (length) => {
      if (length === 0) return
      await nextTick()
      initChart(buildOption(), false)
    }
  )

  watch(
    () => [
      store.chartShowFittedLines,
      store.totalSeriesRows.length,
      store.countryStructureRows.length,
      store.forecastTimelineRows.length,
      store.targetMonth,
      store.reconciliationAlgorithm,
      JSON.stringify(store.reconciliationResults)
    ],
    () => updateChart(buildOption())
  )
</script>
