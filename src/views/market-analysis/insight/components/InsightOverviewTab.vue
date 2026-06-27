<template>
  <template v-if="true">
    <!-- 训练进度条（分国预测时展示） -->
    <TrainingProgressBar />

    <ElCard v-if="emptyStateMessage" shadow="never" class="art-custom-card mb-4">
      <ElEmpty :description="emptyStateMessage" />
    </ElCard>

    <!-- P0: 图表上移 — "结论→证据→理由" 认知流 -->
    <ElCard shadow="never" class="art-custom-card mb-4 chart-card chart-card--primary">
      <template #header>
        <div class="panel-header panel-header--stack">
          <div>
            <span>进口数量主视图</span>
            <span class="panel-subtitle"
              >拆成上层总计趋势 + 下层国别份额，时间轴联动，便于同时看总量与结构</span
            >
          </div>
          <button class="settings-trigger" type="button" @click="store.settingsPanelVisible = true"
            >调整预测设置</button
          >
        </div>
      </template>
      <div class="dual-chart-layout">
        <section class="dual-chart-panel dual-chart-panel--primary">
          <div class="dual-chart-panel__head">
            <div>
              <strong>进口量走势</strong>
              <p>保留预测起点与预测带，专门服务于总量判断</p>
            </div>
            <div style="display: flex; align-items: center; gap: 12px">
              <ElSwitch
                v-model="store.chartShowFittedLines"
                size="small"
                active-text="显示历史拟合线"
              />
              <span class="panel-badge panel-badge--forecast">Total Line</span>
            </div>
          </div>
          <ChartErrorBoundary chart-name="进口量走势">
            <div ref="combinedChartRef" class="chart-shell chart-shell--main-top"></div>
          </ChartErrorBoundary>
        </section>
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

    <!-- 分国预测摘要 -->
    <CountryForecastSummary v-if="hasCountryModelData" />

    <!-- 多模型诊断概览（替换原"系统推荐模型 card"，含全部 15 个模型） -->
    <MultiModelDiagnosticsSummary
      v-if="hasDiagnosticsMap"
      :diagnostics-map="store.modelDiagnosticsMap"
      :label-of="labelOf"
      :color-of="colorOf"
      :visible-model-keys="visibleModelKeys"
      :is-all-visible="isAllVisible"
      :metrics-lookup="metricsLookup"
      @toggle-model="onToggleModel"
      @toggle-all="onToggleAll"
    />
  </template>
</template>

<script setup lang="ts">
  import { computed } from 'vue'
  import { useMarketInsightStore } from '@/store/modules/market-insight'
  import { COUNTRY_KEYS } from '../composables/useInsightState'
  import { useInsightFormatters } from '../composables/useInsightFormatters'
  import { useInsightComputed } from '../composables/useInsightComputed'
  import { useMultiModelVisibility } from '../composables/useMultiModelVisibility'
  import ChartErrorBoundary from './ChartErrorBoundary.vue'
  import CountryForecastSummary from './CountryForecastSummary.vue'
  import TrainingProgressBar from './TrainingProgressBar.vue'
  import MultiModelDiagnosticsSummary from './MultiModelDiagnosticsSummary.vue'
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
  const { formatTon, formatPercent, formatDecimalWithUnit, buildMonthRangeFromList } =
    useInsightFormatters()

  const computedResults = useInsightComputed({
    buildMonthRangeFromList,
    calculateForecastHorizon: props.actionsModule.calculateForecastHorizon
  })

  const { topCountryShareSummary, emptyStateMessage, hasCountrySeriesData } = computedResults

  const { combinedChartRef, countryShareChartRef } = props.chartsModule

  // ── 多模型诊断概览：直接来自 store.modelDiagnosticsMap，候选包含全部 15 个训练模型 ──
  // 不再使用 useInsightComputed 派生的 rankedModelRecommendations（已删除系统推荐 card）。
  const hasDiagnosticsMap = computed(() => Object.keys(store.modelDiagnosticsMap ?? {}).length > 0)

  // 分国预测数据是否存在
  const hasCountryModelData = computed(
    () => Object.keys(store.countryModelDetailMap ?? {}).length > 0
  )

  // 共享同一份 visibility 实例，确保总览表格的 chip 与诊断 tab 的 chip 状态同步
  const visibility = useMultiModelVisibility(
    computed(() => store.modelDiagnosticsMap ?? {}),
    {
      labelResolver: (key) => store.modelDetailMap?.[key]?.model_name ?? key
    }
  )
  const { visibleModelKeys, isAllVisible, toggleModel, setAllVisible } = visibility
  const colorOf = visibility.colorOf
  const labelOf = visibility.labelOf
  const onToggleModel = (key: string) => toggleModel(key)
  const onToggleAll = (visible: boolean) => setAllVisible(visible)

  /** 指标对照表（用于表格的 MAPE / RMSE / MBE / 峰值偏差 / Ljung-Box p / 样本量 列） */
  // modelDetailMap 始终包含所有模型的 metrics（mape/rmse/mbe/peak_deviation），
  // 而 modelResults 可能缺失部分模型（仅来自 getModelResultsHistory 或旧缓存）。
  // 这里先从 modelDetailMap 提取基础指标，再从 modelResults 补充 lb_pvalue/sample_size/status。
  const metricsLookup = computed<
    Record<
      string,
      {
        mape?: number | null
        rmse?: number | null
        mbe?: number | null
        peak_deviation?: number | null
        lb_pvalue?: number | null
        sample_size?: number | null
        status?: string
        error_message?: string | null
      }
    >
  >(() => {
    const out: Record<
      string,
      {
        mape?: number | null
        rmse?: number | null
        mbe?: number | null
        peak_deviation?: number | null
        lb_pvalue?: number | null
        sample_size?: number | null
        status?: string
        error_message?: string | null
      }
    > = {}
    const detailMap = store.modelDetailMap ?? {}
    const resultMap = store.modelResults ?? {}

    // 第 1 步：从 modelDetailMap 提取所有模型的基础指标（始终有效）
    for (const [modelKey, detail] of Object.entries(detailMap)) {
      const m = detail?.metrics
      out[modelKey] = {
        mape: m?.mape ?? null,
        rmse: m?.rmse ?? null,
        mbe: m?.mbe ?? null,
        peak_deviation: m?.peak_deviation ?? null,
        status: detail?.status ?? 'success',
        error_message: detail?.error_message ?? null
      }
    }

    // 第 2 步：从 modelResults 补充 lb_pvalue / sample_size / status（覆盖第 1 步的 status）
    // modelResults 的 key 是 model_name（如 "ARIMA"），需要映射到 model_key
    const nameToKey: Record<string, string> = {}
    for (const [modelKey, detail] of Object.entries(detailMap)) {
      if (detail?.model_name) nameToKey[detail.model_name] = modelKey
    }
    for (const [name, row] of Object.entries(resultMap)) {
      const modelKey = nameToKey[name] ?? name
      if (!out[modelKey]) {
        // 兜底：modelDetailMap 中不存在该模型，从 modelResults 补全全部字段
        out[modelKey] = {
          mape: row.backtest_mape ?? null,
          rmse: row.backtest_rmse ?? null,
          mbe: row.backtest_mbe ?? null,
          peak_deviation: row.backtest_peak_deviation ?? null,
          status: row.status ?? 'success',
          error_message: row.error_message ?? null
        }
      }
      // 补充/覆盖 lb_pvalue 和 sample_size（modelResults 中有，modelDetailMap 中没有）
      out[modelKey].lb_pvalue = typeof row.lb_pvalue === 'number' ? row.lb_pvalue : null
      out[modelKey].sample_size = typeof row.sample_size === 'number' ? row.sample_size : null
      // 覆盖 status（modelResults 中的 status 更准确，如 "failed"）
      if (row.status) out[modelKey].status = row.status
      if (row.error_message != null) out[modelKey].error_message = row.error_message
    }
    return out
  })
</script>
