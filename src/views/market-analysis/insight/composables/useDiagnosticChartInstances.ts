/**
 * useDiagnosticChartInstances
 * 统一管理 9 个诊断图表 useChart 实例，返回所有 ref / init / getter。
 */
import { useChart } from '@/composables'

export function useDiagnosticChartInstances() {
  const h = useChart() // P0-1a: 残差直方图
  const rt = useChart() // P0-1b: 残差时序
  const acf = useChart() // P0-2:  残差 ACF
  const rae = useChart() // P0-3:  滚动 AE
  const ap = useChart() // P1-1:  ACF/PACF
  const ps = useChart() // P1-2:  相空间
  const qq = useChart() // P1-3:  Q-Q
  const bs = useChart() // P2-1:  Bootstrap
  const lc = useChart() // P2-2:  滞后项系数

  return {
    histogramChartRef: h.chartRef,
    initHistogramChart: h.initChart,
    updateHistogramChart: h.updateChart,
    isHistogramChartInitialized: h.isChartInitialized,
    getHistogramInstance: h.getChartInstance,
    residualTimelineChartRef: rt.chartRef,
    initResidualTimelineChart: rt.initChart,
    updateResidualTimelineChart: rt.updateChart,
    isResidualTimelineChartInitialized: rt.isChartInitialized,
    getResidualTimelineInstance: rt.getChartInstance,
    residualAcfChartRef: acf.chartRef,
    initResidualAcfChart: acf.initChart,
    updateResidualAcfChart: acf.updateChart,
    isResidualAcfChartInitialized: acf.isChartInitialized,
    getResidualAcfInstance: acf.getChartInstance,
    rollingAeChartRef: rae.chartRef,
    initRollingAeChart: rae.initChart,
    updateRollingAeChart: rae.updateChart,
    isRollingAeChartInitialized: rae.isChartInitialized,
    getRollingAeInstance: rae.getChartInstance,
    acfpacfChartRef: ap.chartRef,
    initAcfpacfChart: ap.initChart,
    updateAcfpacfChart: ap.updateChart,
    isAcfpacfChartInitialized: ap.isChartInitialized,
    getAcfpacfInstance: ap.getChartInstance,
    phaseSpaceChartRef: ps.chartRef,
    initPhaseSpaceChart: ps.initChart,
    updatePhaseSpaceChart: ps.updateChart,
    isPhaseSpaceChartInitialized: ps.isChartInitialized,
    getPhaseSpaceInstance: ps.getChartInstance,
    qqChartRef: qq.chartRef,
    initQQChart: qq.initChart,
    updateQQChart: qq.updateChart,
    isQQChartInitialized: qq.isChartInitialized,
    getQQInstance: qq.getChartInstance,
    bootstrapChartRef: bs.chartRef,
    initBootstrapChart: bs.initChart,
    updateBootstrapChart: bs.updateChart,
    isBootstrapChartInitialized: bs.isChartInitialized,
    getBootstrapInstance: bs.getChartInstance,
    lagCoefChartRef: lc.chartRef,
    initLagCoefChart: lc.initChart,
    updateLagCoefChart: lc.updateChart,
    isLagCoefChartInitialized: lc.isChartInitialized,
    getLagCoefInstance: lc.getChartInstance
  }
}
