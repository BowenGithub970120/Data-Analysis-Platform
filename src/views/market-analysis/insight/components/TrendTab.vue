<template>
  <div class="pane-stack">
    <!-- 多国走势 -->
    <section class="panel">
      <div class="panel-head">
        <div class="panel-head__title">
          <strong>多国进口量走势</strong>
          <span>历史实际 + 分国预测，总计线加粗；点击图例可隐藏单国</span>
        </div>
        <div class="panel-head__tools">
          <div class="seg">
            <button
              type="button"
              :class="{ 'is-on': store.chartShowFittedLines }"
              @click="store.chartShowFittedLines = !store.chartShowFittedLines"
            >
              显示拟合值
            </button>
          </div>
        </div>
      </div>
      <div class="panel-body">
        <ChartErrorBoundary chart-name="多国进口量走势">
          <div ref="countryLineChartRef" class="chart-stage chart-stage--main"></div>
        </ChartErrorBoundary>
      </div>
    </section>

    <div class="grid-2 is-equal">
      <!-- 国别份额 -->
      <section class="panel">
        <div class="panel-head">
          <div class="panel-head__title">
            <strong>国别份额演化</strong>
            <span>按月份堆叠，观察来源结构切换</span>
          </div>
        </div>
        <div class="panel-body">
          <ChartErrorBoundary chart-name="国别份额">
            <div ref="shareChartRef" class="chart-stage chart-stage--side"></div>
          </ChartErrorBoundary>
          <div v-if="!hasCountryStructure" class="notice">
            <span>暂无可展示的国别结构数据，请先同步数据源或调整目标月份。</span>
          </div>
        </div>
      </section>

      <!-- 结构与波动 -->
      <section class="panel">
        <div class="panel-head">
          <div class="panel-head__title">
            <strong>结构与波动</strong>
            <span>份额变化最快的国家与历史波动率</span>
          </div>
        </div>
        <div class="panel-body panel-body--tight">
          <table v-if="structureRows.length" class="dt">
            <thead>
              <tr>
                <th>国家</th>
                <th class="is-num">本月份额</th>
                <th class="is-num">环比</th>
                <th class="is-num">12 月波动率</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in structureRows" :key="row.key">
                <td>{{ row.label }}</td>
                <td class="is-num">{{ row.share === null ? '—' : `${row.share.toFixed(1)}%` }}</td>
                <td class="is-num">
                  <span
                    v-if="row.deltaPp !== null"
                    class="delta"
                    :class="row.deltaPp >= 0 ? 'is-pos' : 'is-neg'"
                  >
                    {{ row.deltaPp >= 0 ? '+' : '−' }}{{ Math.abs(row.deltaPp).toFixed(1) }}pp
                  </span>
                  <span v-else>—</span>
                </td>
                <td class="is-num">{{
                  row.volatility === null ? '—' : `${row.volatility.toFixed(1)}%`
                }}</td>
              </tr>
            </tbody>
          </table>
          <div v-else class="notice">
            <span>暂无分国历史序列，无法计算份额与波动率。</span>
          </div>
        </div>
      </section>
    </div>

    <!-- 季节分解：趋势 / 季节 / 残差 -->
    <section class="panel">
      <div class="panel-head">
        <div class="panel-head__title">
          <strong>季节分解</strong>
          <span>趋势 / 季节 / 残差三段分解，用于判断季节性强度与近期异常</span>
        </div>
        <div class="panel-head__tools">
          <ElSelect
            v-model="store.selectedSeasonalSeries"
            multiple
            collapse-tags
            collapse-tags-tooltip
            size="small"
            placeholder="选择分解序列"
            class="seasonal-select"
          >
            <ElOption
              v-for="col in store.availableColumns"
              :key="col.col_key"
              :label="col.col_label"
              :value="col.col_key"
            />
          </ElSelect>
        </div>
      </div>
      <div class="panel-body">
        <div ref="seasonalChartRef" class="chart-stage chart-stage--main"></div>
        <div v-if="!hasSeasonalData" class="notice">
          <span>当前选择未返回季节分解数据，请先在设置中调整季节周期或完成一次训练。</span>
        </div>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
  import { computed, nextTick, onMounted, watch } from 'vue'
  import { ElOption, ElSelect } from 'element-plus'
  import { useChart } from '@/composables'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { COUNTRY_KEYS, COUNTRY_SUMMARY_LABELS } from '../composables/useInsightState'
  import { useCountryLineChart } from '../composables/charts/useCountryLineChart'
  import { buildCountryShareChartOption } from '../composables/charts/useCountryShareChart'
  import { buildSeasonalChartOption } from '../composables/charts/useSeasonalChart'
  import type { MarketInsightChartRow } from '@/api/market/market-insight'
  import ChartErrorBoundary from './ChartErrorBoundary.vue'

  const store = useMarketInsightStore()
  const { formatDecimal, formatMonthAxis, normalizeMonthText, buildMonthRangeFromList } =
    useInsightFormatters()

  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: () => Math.max(1, store.forecastHorizon || 1)
  })
  const { dualChartMonths, topCountryShareSummary, hasCountrySeriesData, selectedSeasonalKeys } =
    computedResults

  const hasCountryStructure = computed(() => COUNTRY_KEYS.some((key) => hasCountrySeriesData(key)))

  // ── 多国走势图 ────────────────────────────────────────────────
  const { countryLineChartRef, initCountryLineChart } = useCountryLineChart(
    store,
    {
      formatDecimal,
      formatMonthAxis,
      normalizeMonthText: (month: string) => normalizeMonthText(month) ?? month,
      buildMonthRangeFromList
    },
    dualChartMonths
  )

  onMounted(async () => {
    await nextTick()
    await initCountryLineChart()
  })

  watch(
    () => dualChartMonths.value.length,
    async (length) => {
      if (length === 0) return
      await nextTick()
      await initCountryLineChart()
    }
  )

  // ── 国别份额图 ────────────────────────────────────────────────
  const {
    chartRef: shareChartRef,
    initChart: initShareChart,
    updateChart: updateShareChart,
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

  const buildShareOption = () =>
    buildCountryShareChartOption(
      store,
      { dualChartMonths, topCountryShareSummary },
      {
        formatDecimal,
        formatMonthAxis,
        normalizeMonthText: (month: string) => normalizeMonthText(month) ?? month,
        buildMonthRangeFromList
      },
      chartHelpers
    )

  onMounted(async () => {
    await nextTick()
    initShareChart(buildShareOption(), !hasCountryStructure.value)
  })

  watch(
    () => [dualChartMonths.value.length, store.chartShowCountryShare],
    async () => {
      await nextTick()
      updateShareChart(buildShareOption())
    }
  )

  // ── 季节分解图 ────────────────────────────────────────────────
  const {
    chartRef: seasonalChartRef,
    initChart: initSeasonalChart,
    updateChart: updateSeasonalChart
  } = useChart()

  const hasSeasonalData = computed(() => selectedSeasonalKeys.value.length > 0)

  const buildSeasonalOption = () =>
    buildSeasonalChartOption(store, { selectedSeasonalKeys }, { formatDecimal }, chartHelpers)

  onMounted(async () => {
    await nextTick()
    initSeasonalChart(buildSeasonalOption(), !hasSeasonalData.value)
  })

  watch(
    () => [selectedSeasonalKeys.value.length, Object.keys(store.seasonalDecompositionMap).length],
    async () => {
      await nextTick()
      updateSeasonalChart(buildSeasonalOption())
    }
  )

  // ── 结构与波动：由分国历史序列派生 ────────────────────────────
  const readValue = (row: MarketInsightChartRow | undefined, key: string): number | null => {
    if (!row) return null
    const raw = (row as unknown as Record<string, unknown>)[key]
    return typeof raw === 'number' ? raw : null
  }

  const structureRows = computed(() => {
    const rows = store.countryStructureRows
    if (!rows?.length) return []
    const rowOf = (month: string) => rows.find((row) => row.month === month)
    // 仅保留有实际值的月份，避免预测月（actual 为空）被当作环比基准
    const months = Array.from(new Set(rows.map((row) => row.month)))
      .filter((month) => readValue(rowOf(month), 'total_import') !== null)
      .sort()
    const lastMonth = months[months.length - 1]
    const prevMonth = months[months.length - 2]
    const tailMonths = months.slice(-12)

    const totalNow = readValue(rowOf(lastMonth), 'total_import')
    const totalPrev = readValue(rowOf(prevMonth), 'total_import')

    return COUNTRY_KEYS.map((key) => {
      const now = readValue(rowOf(lastMonth), key)
      const prev = readValue(rowOf(prevMonth), key)
      const share = now !== null && totalNow ? (now / totalNow) * 100 : null
      const sharePrev = prev !== null && totalPrev ? (prev / totalPrev) * 100 : null
      const series = tailMonths
        .map((month) => readValue(rowOf(month), key))
        .filter((value): value is number => value !== null)
      let volatility: number | null = null
      if (series.length >= 3) {
        const mean = series.reduce((sum, value) => sum + value, 0) / series.length
        const variance = series.reduce((sum, value) => sum + (value - mean) ** 2, 0) / series.length
        volatility = mean > 0 ? (Math.sqrt(variance) / mean) * 100 : null
      }
      return {
        key,
        label: COUNTRY_SUMMARY_LABELS[key] || key,
        share,
        deltaPp: share !== null && sharePrev !== null ? share - sharePrev : null,
        volatility
      }
    })
      .filter((row) => row.share !== null)
      .sort((a, b) => (b.share ?? 0) - (a.share ?? 0))
  })
</script>

<style lang="scss" scoped>
  .seasonal-select {
    width: 280px;
  }
</style>
