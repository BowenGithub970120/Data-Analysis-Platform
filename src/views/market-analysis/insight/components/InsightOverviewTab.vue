<template>
  <template v-if="true">
    <!-- 训练进度条（分国预测时展示） -->
    <TrainingProgressBar />

    <ElCard v-if="emptyStateMessage" shadow="never" class="art-custom-card mb-4">
      <ElEmpty :description="emptyStateMessage" />
    </ElCard>

    <!-- 进口量主视图：多国走势 + 国别份额 -->
    <ElCard shadow="never" class="art-custom-card mb-4 chart-card chart-card--primary">
      <template #header>
        <div class="panel-header panel-header--stack">
          <div>
            <span>进口数量主视图</span>
            <span class="panel-subtitle"
              >分国走势对比 + 国别份额，时间轴联动，Bottom-Up 预测视图</span
            >
          </div>
          <button
            v-auth="'market-analysis:insight:config'"
            class="settings-trigger"
            type="button"
            @click="store.settingsPanelVisible = true"
          >
            调整预测设置
          </button>
        </div>
      </template>
      <div class="dual-chart-layout">
        <!-- 左侧：多国走势图 -->
        <section class="dual-chart-panel dual-chart-panel--primary">
          <div class="dual-chart-panel__head">
            <div>
              <strong>进口量走势图</strong>
              <p>底部显示各国历史 + 预测线，总计线加粗显示，支持 Legend 切换</p>
            </div>
            <div style="display: flex; flex-wrap: wrap; gap: 12px; align-items: center">
              <ElRadioGroup v-model="store.reconciliationAlgorithm" size="small">
                <ElRadioButton value="proportional">比例</ElRadioButton>
                <ElRadioButton value="ols">OLS</ElRadioButton>
                <ElRadioButton value="mint">MinT</ElRadioButton>
              </ElRadioGroup>
              <ElSwitch
                v-model="store.chartShowFittedLines"
                size="small"
                active-text="显示拟合值"
              />
              <span class="panel-badge panel-badge--forecast">Bottom-Up</span>
            </div>
          </div>
          <ChartErrorBoundary chart-name="多国进口量走势">
            <div ref="countryLineChartRef" class="chart-shell chart-shell--main-top"></div>
          </ChartErrorBoundary>
        </section>

        <!-- 右侧：国别份额 -->
        <section class="dual-chart-panel dual-chart-panel--secondary">
          <div class="dual-chart-panel__head">
            <div>
              <strong>国别份额</strong>
              <p>按月份叠加展示各来源国占比，与上层时间轴联动观察结构切换</p>
            </div>
          </div>
          <div class="chart-share-summary">
            <div
              v-for="item in topCountryShareSummary"
              :key="item.label"
              class="chart-share-summary__item"
            >
              <span class="chart-share-summary__rank">{{ item.rank }}</span>
              <div class="chart-share-summary__body">
                <div class="chart-share-summary__head">
                  <span class="chart-share-summary__label">{{ item.label }}</span>
                  <span class="chart-share-summary__delta">{{ item.deltaText }}</span>
                </div>
                <div class="chart-share-summary__metrics">
                  <strong>{{ item.share.toFixed(1) }}%</strong>
                  <small>{{ formatTon(item.value) }}</small>
                </div>
                <div class="chart-share-summary__bar">
                  <span
                    class="chart-share-summary__bar-fill"
                    :style="{ width: `${item.share}%` }"
                  ></span>
                </div>
              </div>
            </div>
          </div>
          <ChartErrorBoundary chart-name="国别份额">
            <div ref="countryShareChartRef" class="chart-shell chart-shell--main-bottom"></div>
          </ChartErrorBoundary>
          <div
            v-if="!COUNTRY_KEYS.some((key) => hasCountrySeriesData(key))"
            class="chart-runtime-empty"
          >
            暂无可展示的国别结构数据，请先同步数据源或调整目标月份。
          </div>
        </section>
      </div>
    </ElCard>

    <!-- 分国预测摘要表 -->
    <CountryForecastSummary v-if="hasCountryModelData" />
  </template>
</template>

<script setup lang="ts">
  import { computed, nextTick, onMounted, watch } from 'vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { COUNTRY_KEYS } from '../composables/useInsightState'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import { useCountryLineChart } from '../composables/charts/useCountryLineChart'
  import ChartErrorBoundary from './ChartErrorBoundary.vue'
  import CountryForecastSummary from './CountryForecastSummary.vue'
  import TrainingProgressBar from './TrainingProgressBar.vue'
  import type { useInsightCharts } from '../composables/useInsightCharts'

  const props = defineProps<{
    chartsModule: ReturnType<typeof useInsightCharts>
    actionsModule: {
      calculateForecastHorizon: (selectedTargetMonth?: string | string[]) => number
    }
  }>()

  defineEmits<{
    saveVersion: []
  }>()

  const store = useMarketInsightStore()
  const {
    formatTon,
    formatPercent,
    formatDecimalWithUnit,
    buildMonthRangeFromList,
    formatDecimal,
    formatMonthAxis,
    normalizeMonthText
  } = useInsightFormatters()

  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: props.actionsModule.calculateForecastHorizon
  })

  const { topCountryShareSummary, emptyStateMessage, hasCountrySeriesData, dualChartMonths } =
    computedResults

  const { countryShareChartRef } = props.chartsModule

  // ── 多国走势图 composable ────────────────────────────────────────
  const { countryLineChartRef, initCountryLineChart } = useCountryLineChart(
    store,
    {
      formatDecimal,
      formatMonthAxis,
      normalizeMonthText: normalizeMonthText as unknown as (m: string) => string,
      buildMonthRangeFromList
    },
    dualChartMonths
  )

  // ── 生命周期：onMounted 中主动初始化图表（修复：之前仅 expose 给父组件但父组件未调用）───
  onMounted(async () => {
    await nextTick()
    // 如果数据已到，直接初始化；否则等 watch 触发
    if (store.forecastTimelineRows?.length > 0) {
      await initCountryLineChart()
    }
  })

  // ── 数据到达后初始化图表（修复：onMounted 时数据可能还没到）────────────────────────────────
  watch(
    () => (store.forecastTimelineRows?.length ?? 0) > 0,
    async (hasData) => {
      if (hasData && countryLineChartRef.value) {
        await nextTick()
        await initCountryLineChart()
      }
    },
    { immediate: true }
  )

  defineExpose({ initCountryLineChart })

  // 分国预测数据是否存在
  const hasCountryModelData = computed(
    () => Object.keys(store.countryModelDetailMap ?? {}).length > 0
  )
</script>
