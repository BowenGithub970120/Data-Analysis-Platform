/**
 * useDiagnosticChartInstances
 * 统一管理 9 个诊断图表 useChart 实例，返回所有 ref / init / getter。
 */
import { useChart } from '@/hooks'

export function useDiagnosticChartInstances() {
  const h = useChart()     // P0-1a: 残差直方图
  const rt = useChart()    // P0-1b: 残差时序
  const acf = useChart()   // P0-2:  残差 ACF
  const rae = useChart()   // P0-3:  滚动 AE
  const ap = useChart()    // P1-1:  ACF/PACF
  const ps = useChart()    // P1-2:  相空间
  const qq = useChart()    // P1-3:  Q-Q
  const bs = useChart()    // P2-1:  Bootstrap
  const lc = useChart()    // P2-2:  滞后项系数

  return {
    histogramChartRef: h.chartRef,        initHistogramChart: h.initChart,        getHistogramInstance: h.getChartInstance,
    residualTimelineChartRef: rt.chartRef, initResidualTimelineChart: rt.initChart, getResidualTimelineInstance: rt.getChartInstance,
    residualAcfChartRef: acf.chartRef,    initResidualAcfChart: acf.initChart,    getResidualAcfInstance: acf.getChartInstance,
    rollingAeChartRef: rae.chartRef,      initRollingAeChart: rae.initChart,      getRollingAeInstance: rae.getChartInstance,
    acfpacfChartRef: ap.chartRef,         initAcfpacfChart: ap.initChart,         getAcfpacfInstance: ap.getChartInstance,
    phaseSpaceChartRef: ps.chartRef,      initPhaseSpaceChart: ps.initChart,      getPhaseSpaceInstance: ps.getChartInstance,
    qqChartRef: qq.chartRef,              initQQChart: qq.initChart,              getQQInstance: qq.getChartInstance,
    bootstrapChartRef: bs.chartRef,       initBootstrapChart: bs.initChart,       getBootstrapInstance: bs.getChartInstance,
    lagCoefChartRef: lc.chartRef,         initLagCoefChart: lc.initChart,         getLagCoefInstance: lc.getChartInstance
  }
}
