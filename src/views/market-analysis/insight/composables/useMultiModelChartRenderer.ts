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
    updateFn: (option: EChartsCoreOption) => void,
    isInitialized: () => boolean,
    option: EChartsCoreOption
  ) {
    if (!refEl) return
    try {
      if (isInitialized()) {
        updateFn(option)
      } else {
        initFn(option)
      }
    } catch (err) {
      console.warn('[MultiModelCharts] 图表初始化/更新失败:', err)
    }
  }

  /** 安全清除已初始化但无数据的图表（避免旧数据残留） */
  function safeClear(
    refEl: HTMLElement | undefined,
    updateFn: (option: EChartsCoreOption) => void,
    isInitialized: () => boolean
  ) {
    if (!refEl || !isInitialized()) return
    try {
      updateFn({ series: [] } as EChartsCoreOption)
    } catch (err) {
      console.warn('[MultiModelCharts] 图表清空失败:', err)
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
        instances.updateHistogramChart,
        instances.isHistogramChartInitialized,
        buildMultiResidualHistogramOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.histogramChartRef.value,
        instances.updateHistogramChart,
        instances.isHistogramChartInitialized
      )
    }
    if (hasMultiResidualDates.value) {
      safeRender(
        instances.residualTimelineChartRef.value,
        instances.initResidualTimelineChart,
        instances.updateResidualTimelineChart,
        instances.isResidualTimelineChartInitialized,
        buildMultiResidualTimelineOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.residualTimelineChartRef.value,
        instances.updateResidualTimelineChart,
        instances.isResidualTimelineChartInitialized
      )
    }
    if (hasMultiResidualAcf.value) {
      safeRender(
        instances.residualAcfChartRef.value,
        instances.initResidualAcfChart,
        instances.updateResidualAcfChart,
        instances.isResidualAcfChartInitialized,
        buildMultiACFOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.residualAcfChartRef.value,
        instances.updateResidualAcfChart,
        instances.isResidualAcfChartInitialized
      )
    }
    if (hasMultiRollingAe.value) {
      safeRender(
        instances.rollingAeChartRef.value,
        instances.initRollingAeChart,
        instances.updateRollingAeChart,
        instances.isRollingAeChartInitialized,
        buildMultiRollingAEOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.rollingAeChartRef.value,
        instances.updateRollingAeChart,
        instances.isRollingAeChartInitialized
      )
    }
    if (hasMultiSeriesAcf.value) {
      safeRender(
        instances.acfpacfChartRef.value,
        instances.initAcfpacfChart,
        instances.updateAcfpacfChart,
        instances.isAcfpacfChartInitialized,
        buildMultiACFPACFOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.acfpacfChartRef.value,
        instances.updateAcfpacfChart,
        instances.isAcfpacfChartInitialized
      )
    }
    if (hasMultiPhaseSpace.value) {
      safeRender(
        instances.phaseSpaceChartRef.value,
        instances.initPhaseSpaceChart,
        instances.updatePhaseSpaceChart,
        instances.isPhaseSpaceChartInitialized,
        buildMultiPhaseSpaceOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.phaseSpaceChartRef.value,
        instances.updatePhaseSpaceChart,
        instances.isPhaseSpaceChartInitialized
      )
    }
    if (hasMultiQQ.value) {
      safeRender(
        instances.qqChartRef.value,
        instances.initQQChart,
        instances.updateQQChart,
        instances.isQQChartInitialized,
        buildMultiQQOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.qqChartRef.value,
        instances.updateQQChart,
        instances.isQQChartInitialized
      )
    }
    if (hasMultiLagCoefficients.value) {
      safeRender(
        instances.lagCoefChartRef.value,
        instances.initLagCoefChart,
        instances.updateLagCoefChart,
        instances.isLagCoefChartInitialized,
        buildMultiLagCoefOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.lagCoefChartRef.value,
        instances.updateLagCoefChart,
        instances.isLagCoefChartInitialized
      )
    }
    if (hasMultiBootstrap.value) {
      safeRender(
        instances.bootstrapChartRef.value,
        instances.initBootstrapChart,
        instances.updateBootstrapChart,
        instances.isBootstrapChartInitialized,
        buildMultiBootstrapBandOption(map, visible, visibility.colorOf, visibility.labelOf)
      )
    } else {
      safeClear(
        instances.bootstrapChartRef.value,
        instances.updateBootstrapChart,
        instances.isBootstrapChartInitialized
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
