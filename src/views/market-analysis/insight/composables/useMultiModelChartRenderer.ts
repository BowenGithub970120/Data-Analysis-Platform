/**
 * useMultiModelChartRenderer
 * 多模型叠加图的渲染 composable
 * 与 useDiagnosticChartRenderer 并列：单模型版按 selected model 画一份，
 * 多模型版按 visible 集合画叠加图，两者共享 ECharts 实例管理。
 */
import { ref, computed, watch, onMounted, onUnmounted, nextTick, type Ref } from 'vue'
import type { EChartsCoreOption } from '@/plugins/echarts'
import type { ModelDiagnosticsMap } from '@/api/market/market-insight'
import {
  buildMultiResidualHistogramOption,
  buildMultiResidualTimelineOption,
  buildMultiACFOption,
  buildMultiRollingAEOption,
  buildMultiACFPACFOption,
  buildMultiPhaseSpaceOption,
  buildMultiQQOption,
  buildMultiLagCoefOption,
  buildMultiBootstrapBandOption
} from './useDiagnosticCharts'
import { useDiagnosticChartInstances } from './useDiagnosticChartInstances'

export function useMultiModelChartRenderer(
  diagnosticsMap: Ref<ModelDiagnosticsMap>,
  visibility: {
    visibleModelKeys: Ref<Set<string>>
    colorOf: (k: string) => string
    labelOf: (k: string) => string
  },
  emitDrilldown?: (payload: { chartType: string; dataPoint: Record<string, unknown> }) => void
) {
  const instances = useDiagnosticChartInstances()

  // ── 空数据判断（多模型版）：candidate 集合非空且至少 1 个可见 ──
  const hasMultiResiduals = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) => visibility.visibleModelKeys.value.has(k) && (d?.residual_kde_x?.length ?? 0) > 0
    )
  })
  const hasMultiResidualDates = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) => visibility.visibleModelKeys.value.has(k) && (d?.residual_dates?.length ?? 0) > 0
    )
  })
  const hasMultiResidualAcf = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) =>
        visibility.visibleModelKeys.value.has(k) && (d?.residual_acf_values?.length ?? 0) > 0
    )
  })
  const hasMultiRollingAe = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) =>
        visibility.visibleModelKeys.value.has(k) && (d?.rolling_ae_values?.length ?? 0) > 0
    )
  })
  const hasMultiSeriesAcf = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) =>
        visibility.visibleModelKeys.value.has(k) && (d?.series_acf_values?.length ?? 0) > 0
    )
  })
  const hasMultiPhaseSpace = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) => visibility.visibleModelKeys.value.has(k) && (d?.phase_space_x?.length ?? 0) >= 2
    )
  })
  const hasMultiQQ = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) => visibility.visibleModelKeys.value.has(k) && (d?.residuals?.length ?? 0) >= 3
    )
  })
  const hasMultiLagCoefficients = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) => visibility.visibleModelKeys.value.has(k) && (d?.lag_coefficients?.length ?? 0) > 0
    )
  })
  const hasMultiBootstrap = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(
      ([k, d]) =>
        visibility.visibleModelKeys.value.has(k) && (d?.bootstrap_point_forecast?.length ?? 0) >= 1
    )
  })

  // ── Candidate 数据判断（无视 visible）：用于保持 DOM 结构不随可见性切换而消失 ──
  const candidateHasResiduals = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.residual_kde_x?.length ?? 0) > 0)
  })
  const candidateHasResidualDates = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.residual_dates?.length ?? 0) > 0)
  })
  const candidateHasResidualAcf = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.residual_acf_values?.length ?? 0) > 0)
  })
  const candidateHasRollingAe = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.rolling_ae_values?.length ?? 0) > 0)
  })
  const candidateHasSeriesAcf = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.series_acf_values?.length ?? 0) > 0)
  })
  const candidateHasPhaseSpace = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.phase_space_x?.length ?? 0) >= 2)
  })
  const candidateHasQQ = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.residuals?.length ?? 0) >= 3)
  })
  const candidateHasLagCoefficients = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.lag_coefficients?.length ?? 0) > 0)
  })
  const candidateHasBootstrap = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => (d?.bootstrap_point_forecast?.length ?? 0) >= 1)
  })

  /** 是否有任何时间序列族模型有诊断数据（无视 visible） */
  const hasAnyTimeSeriesDiagnostics = computed(() => {
    const m = diagnosticsMap.value
    if (!m) return false
    return Object.entries(m).some(([k, d]) => d?.is_time_series)
  })

  function safeRender(
    refEl: HTMLElement | undefined,
    initFn: (option: EChartsCoreOption) => void,
    option: EChartsCoreOption
  ) {
    if (!refEl) return
    try {
      initFn(option)
    } catch (err) {
      console.warn('[MultiModelCharts] 图表初始化失败:', err)
    }
  }

  async function renderAllCharts() {
    await nextTick()
    const map = diagnosticsMap.value
    if (!map || Object.keys(map).length === 0) return
    const visible = visibility.visibleModelKeys.value

    if (hasMultiResiduals.value) {
      safeRender(
        instances.histogramChartRef.value,
        instances.initHistogramChart,
        buildMultiResidualHistogramOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
    if (hasMultiResidualDates.value) {
      safeRender(
        instances.residualTimelineChartRef.value,
        instances.initResidualTimelineChart,
        buildMultiResidualTimelineOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
    if (hasMultiResidualAcf.value) {
      safeRender(
        instances.residualAcfChartRef.value,
        instances.initResidualAcfChart,
        buildMultiACFOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
    if (hasMultiRollingAe.value) {
      safeRender(
        instances.rollingAeChartRef.value,
        instances.initRollingAeChart,
        buildMultiRollingAEOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
    if (hasMultiSeriesAcf.value) {
      safeRender(
        instances.acfpacfChartRef.value,
        instances.initAcfpacfChart,
        buildMultiACFPACFOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
    if (hasMultiPhaseSpace.value) {
      safeRender(
        instances.phaseSpaceChartRef.value,
        instances.initPhaseSpaceChart,
        buildMultiPhaseSpaceOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
    if (hasMultiQQ.value) {
      safeRender(
        instances.qqChartRef.value,
        instances.initQQChart,
        buildMultiQQOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
    if (hasMultiLagCoefficients.value) {
      safeRender(
        instances.lagCoefChartRef.value,
        instances.initLagCoefChart,
        buildMultiLagCoefOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
    if (hasMultiBootstrap.value) {
      safeRender(
        instances.bootstrapChartRef.value,
        instances.initBootstrapChart,
        buildMultiBootstrapBandOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    }
  }

  let renderTimer: ReturnType<typeof setTimeout> | null = null

  // ── 联动下钻：每个 chart instance 绑一次 click → emit('drilldown') ──
  interface EChartsInstance {
    off: (event: string) => void
    on: (
      event: string,
      handler: (params: {
        name?: string
        value?: unknown
        seriesName?: string
        dataIndex?: number
      }) => void
    ) => void
  }

  function bindDrilldown(instance: EChartsInstance | null, chartType: string) {
    if (!instance || !emitDrilldown) return
    instance.off('click')
    instance.on('click', (params) => {
      emitDrilldown({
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

  async function bindAllDrilldowns() {
    await nextTick()
    bindDrilldown(instances.getHistogramInstance() as EChartsInstance | null, 'multi_residual_kde')
    bindDrilldown(
      instances.getResidualTimelineInstance() as EChartsInstance | null,
      'multi_residual_timeline'
    )
    bindDrilldown(
      instances.getResidualAcfInstance() as EChartsInstance | null,
      'multi_residual_acf'
    )
    bindDrilldown(instances.getRollingAeInstance() as EChartsInstance | null, 'multi_rolling_ae')
    bindDrilldown(instances.getPhaseSpaceInstance() as EChartsInstance | null, 'multi_phase_space')
    bindDrilldown(instances.getQQInstance() as EChartsInstance | null, 'multi_qq_plot')
  }

  // 包装 renderAllCharts 渲染完后绑定 drilldown
  const _origRender = renderAllCharts
  async function renderWithDrilldown() {
    await _origRender()
    await bindAllDrilldowns()
  }

  onMounted(() => {
    renderTimer = setTimeout(() => {
      renderWithDrilldown()
    }, 100)
  })
  onUnmounted(() => {
    if (renderTimer) {
      clearTimeout(renderTimer)
      renderTimer = null
    }
  })

  watch(
    () => diagnosticsMap.value,
    () => {
      renderTimer = setTimeout(() => {
        renderWithDrilldown()
      }, 50)
    },
    { deep: true }
  )
  watch(
    () => visibility.visibleModelKeys.value,
    () => {
      renderTimer = setTimeout(() => {
        renderWithDrilldown()
      }, 50)
    },
    { deep: true }
  )

  return {
    ...instances,
    hasMultiResiduals,
    hasMultiResidualDates,
    hasMultiResidualAcf,
    hasMultiRollingAe,
    hasMultiSeriesAcf,
    hasMultiPhaseSpace,
    hasMultiQQ,
    hasMultiLagCoefficients,
    hasMultiBootstrap,

    candidateHasResiduals,
    candidateHasResidualDates,
    candidateHasResidualAcf,
    candidateHasRollingAe,
    candidateHasSeriesAcf,
    candidateHasPhaseSpace,
    candidateHasQQ,
    candidateHasLagCoefficients,
    candidateHasBootstrap,

    hasAnyTimeSeriesDiagnostics,
    renderAllCharts
  }
}
