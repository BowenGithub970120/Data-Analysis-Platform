/**
 * useDiagnosticChartRenderer
 * 统一管理 9 个诊断图表的渲染逻辑、空数据判断、联动事件绑定及生命周期。
 * 从 InsightDiagnosticCharts.vue 中抽离，保持组件 ≤250 行。
 */
import { ref, computed, watch, onMounted, onUnmounted, nextTick, type Ref } from 'vue'
import type { EChartsCoreOption } from '@/plugins/echarts'
import type { ModelDiagnosticsData, BootstrapBandData } from '@/api/market/market-insight'
import {
  buildResidualHistogramOption,
  buildResidualTimelineOption,
  buildACFBarOption,
  buildRollingAELineOption,
  buildACFPACFDualOption,
  buildPhaseSpaceScatterOption,
  buildQQPlotOption,
  buildBootstrapBandOption,
  buildLagCoefBarOption,
  computeQQData
} from './useDiagnosticCharts'
import { useDiagnosticChartInstances } from './useDiagnosticChartInstances'

export function useDiagnosticChartRenderer(
  diagnostics: Ref<ModelDiagnosticsData | null | undefined>,
  bootstrap: Ref<BootstrapBandData | null | undefined>,
  emit: (e: 'drilldown', payload: { chartType: string; dataPoint: Record<string, unknown> }) => void
) {
  const instances = useDiagnosticChartInstances()

  // ── 状态 ──────────────────────────────────────────────────────
  const showDrilldownHint = ref(true)

  // ── 模型族判断 ────────────────────────────────────────────────
  const isTimeSeries = computed(() => diagnostics.value?.is_time_series ?? false)

  // ── 图表空数据判断 ────────────────────────────────────────────
  const hasResiduals = computed(() => (diagnostics.value?.residuals?.length ?? 0) > 0)
  const hasResidualDates = computed(() => (diagnostics.value?.residual_dates?.length ?? 0) > 0)
  const hasResidualAcf = computed(() => (diagnostics.value?.residual_acf_values?.length ?? 0) > 0)
  const hasRollingAe = computed(() => (diagnostics.value?.rolling_ae_values?.length ?? 0) > 0)
  const hasSeriesAcf = computed(() => (diagnostics.value?.series_acf_values?.length ?? 0) > 0)
  const hasPhaseSpace = computed(() => (diagnostics.value?.phase_space_x?.length ?? 0) >= 2)
  const hasResidualsForQQ = computed(() => (diagnostics.value?.residuals?.length ?? 0) >= 3)
  const hasLagCoefficients = computed(() => (diagnostics.value?.lag_coefficients?.length ?? 0) > 0)

  // ── Q-Q 数据（前端算，memo）───────────────────────────────────
  const qqData = computed(() => {
    const residuals = diagnostics.value?.residuals ?? []
    return computeQQData(residuals)
  })

  // ── 图表点击 → drilldown ──────────────────────────────────────
  function bindDrilldown(
    instance: ReturnType<typeof instances.getHistogramInstance>,
    chartType: string
  ) {
    if (!instance) return
    instance.off('click')
    // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
    instance.on('click', (params: any) => {
      emit('drilldown', {
        chartType,
        dataPoint: {
          name: params.name,
          value: params.value,
          seriesName: params.seriesName,
          dataIndex: params.dataIndex
        }
      })
    })
  }

  // ── 安全初始化：仅当容器存在且数据就绪时渲染 ──────────────────
  function safeRender(
    refEl: HTMLElement | undefined,
    initFn: (option: EChartsCoreOption) => void,
    option: EChartsCoreOption
  ) {
    if (!refEl) return
    try {
      initFn(option)
    } catch (err) {
      console.warn('[InsightDiagnosticCharts] 图表初始化失败:', err)
    }
  }

  // ── 渲染所有 P0/P1/P2 图表 ────────────────────────────────────
  async function renderAllCharts() {
    await nextTick()
    const diag = diagnostics.value
    if (!diag || !diag.is_time_series) return

    // P0-1a: 残差直方图
    if (hasResiduals.value) {
      safeRender(
        instances.histogramChartRef.value,
        instances.initHistogramChart,
        buildResidualHistogramOption(diag)
      )
    }
    // P0-1b: 残差时序
    if (hasResidualDates.value) {
      safeRender(
        instances.residualTimelineChartRef.value,
        instances.initResidualTimelineChart,
        buildResidualTimelineOption(diag)
      )
    }
    // P0-2: 残差 ACF
    if (hasResidualAcf.value) {
      safeRender(
        instances.residualAcfChartRef.value,
        instances.initResidualAcfChart,
        buildACFBarOption(
          diag.residual_acf_lags ?? [],
          diag.residual_acf_values ?? [],
          diag.residual_acf_ci_upper ?? [],
          diag.residual_acf_ci_lower ?? []
        )
      )
    }
    // P0-3: 滚动 AE
    if (hasRollingAe.value) {
      safeRender(
        instances.rollingAeChartRef.value,
        instances.initRollingAeChart,
        buildRollingAELineOption(
          diag.rolling_ae_months ?? [],
          diag.rolling_ae_values ?? [],
          diag.rolling_ae_mae ?? 0
        )
      )
    }
    // P1-1: ACF/PACF
    if (hasSeriesAcf.value) {
      safeRender(
        instances.acfpacfChartRef.value,
        instances.initAcfpacfChart,
        buildACFPACFDualOption(
          diag.series_acf_lags ?? [],
          diag.series_acf_values ?? [],
          diag.series_pacf_lags ?? [],
          diag.series_pacf_values ?? []
        )
      )
    }
    // P1-2: 相空间
    if (hasPhaseSpace.value) {
      safeRender(
        instances.phaseSpaceChartRef.value,
        instances.initPhaseSpaceChart,
        buildPhaseSpaceScatterOption(
          diag.phase_space_x ?? [],
          diag.phase_space_y ?? [],
          diag.phase_space_regression_slope ?? 0,
          diag.phase_space_regression_intercept ?? 0
        )
      )
    }
    // P1-3: Q-Q
    if (hasResidualsForQQ.value) {
      safeRender(
        instances.qqChartRef.value,
        instances.initQQChart,
        buildQQPlotOption(qqData.value.sample, qqData.value.theoretical)
      )
    }
    // P2-1: Bootstrap
    if (bootstrap.value) {
      safeRender(
        instances.bootstrapChartRef.value,
        instances.initBootstrapChart,
        buildBootstrapBandOption(bootstrap.value)
      )
    }
    // P2-2: 滞后项系数
    if (hasLagCoefficients.value) {
      safeRender(
        instances.lagCoefChartRef.value,
        instances.initLagCoefChart,
        buildLagCoefBarOption(diag.lag_coefficients ?? [])
      )
    }

    // 绑定联动事件
    await nextTick()
    bindDrilldown(instances.getHistogramInstance(), 'residual_histogram')
    bindDrilldown(instances.getResidualTimelineInstance(), 'residual_timeline')
    bindDrilldown(instances.getResidualAcfInstance(), 'residual_acf')
    bindDrilldown(instances.getRollingAeInstance(), 'rolling_ae')
    bindDrilldown(instances.getPhaseSpaceInstance(), 'phase_space')
    bindDrilldown(instances.getQQInstance(), 'qq_plot')
  }

  // ── 生命周期 ──────────────────────────────────────────────────
  let renderTimer: ReturnType<typeof setTimeout> | null = null

  onMounted(() => {
    renderTimer = setTimeout(() => {
      renderAllCharts()
    }, 100)
  })

  onUnmounted(() => {
    if (renderTimer) {
      clearTimeout(renderTimer)
      renderTimer = null
    }
  })

  watch(
    () => diagnostics.value,
    () => {
      if (renderTimer) clearTimeout(renderTimer)
      renderTimer = setTimeout(() => {
        renderAllCharts()
      }, 50)
    }
  )

  watch(
    () => bootstrap.value,
    () => {
      if (renderTimer) clearTimeout(renderTimer)
      renderTimer = setTimeout(() => {
        renderAllCharts()
      }, 50)
    }
  )

  return {
    ...instances,
    isTimeSeries,
    hasResiduals,
    hasResidualDates,
    hasResidualAcf,
    hasRollingAe,
    hasSeriesAcf,
    hasPhaseSpace,
    hasResidualsForQQ,
    hasLagCoefficients,
    qqData,
    showDrilldownHint,
    renderAllCharts
  }
}
