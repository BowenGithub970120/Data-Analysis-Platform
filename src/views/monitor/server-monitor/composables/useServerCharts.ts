/**
 * useServerCharts — ECharts 实例生命周期管理
 *
 * 职责：
 * - 统一管理 CPU/内存仪表盘（2 个实例）
 * - 统一管理应用监控 5 个仪表盘图表
 * - 封装 init/update/resize/dispose 全生命周期
 * - 提供 ResizeObserver 兜底（DOM 延迟获得尺寸时触发初始化）
 */
import { type Ref } from 'vue'
import { nextTick } from 'vue'
import { echarts, graphic, type EChartsCoreOption, type EChartsType } from '@/plugins/echarts'
import type { SlowRequestPoint, CacheHitRatePoint } from '@/api/monitor/prometheus'

// ── 系统资源图表数据类型 ─────────────────────────────
export interface AppChartData {
  httpLatency: Array<{
    endpoint: string
    method: string
    timestamp: number
    latency: number
    statusCode: number
  }>
  slowRequests: SlowRequestPoint[]
  cacheHitRate: CacheHitRatePoint[]
  dbQueryDuration: Array<{ bucket: string; count: number; avgDuration: number }>
  circuitBreaker: Array<{
    name: string
    state: string
    failureCount: number
    successCount: number
    lastFailureTime?: number
    totalRequests: number
  }>
  systemResource: {
    cpu: number
    memory: number
    disk: number
    networkIn: number
    networkOut: number
  }
}

// ── Gauge 仪表盘工厂函数 ────────────────────────────
type GaugeChartData = {
  usage?: number
  percent?: number
} | null

function createGaugeOption(value: number, name: string): EChartsCoreOption {
  return {
    series: [
      {
        type: 'gauge',
        startAngle: 180,
        endAngle: 0,
        min: 0,
        max: 100,
        splitNumber: 10,
        axisLine: {
          lineStyle: {
            width: 8,
            color: [
              [0.7, '#67c23a'],
              [0.9, '#e6a23c'],
              [1, '#f56c6c']
            ]
          }
        },
        pointer: {
          icon: 'path://M12.8,0.7l12,40.1H0.7L12.8,0.7z',
          length: '60%',
          width: 8,
          offsetCenter: [0, '-60%'],
          itemStyle: { color: 'inherit' }
        },
        axisTick: { length: 8, lineStyle: { color: 'inherit', width: 1 } },
        splitLine: { length: 12, lineStyle: { color: 'inherit', width: 2 } },
        axisLabel: {
          color: '#464646',
          fontSize: 12,
          distance: -50,
          formatter: (v: number) => (v === 50 ? '50%' : '')
        },
        title: { offsetCenter: [0, '-20%'], fontSize: 16, color: '#464646' },
        detail: {
          fontSize: 28,
          offsetCenter: [0, '0%'],
          valueAnimation: true,
          formatter: (v: number) => v.toFixed(1) + '%',
          color: 'inherit'
        },
        data: [{ value, name }]
      }
    ]
  } as EChartsCoreOption
}

export function useServerCharts(
  cpuChartRef: Ref<HTMLElement | undefined>,
  memoryChartRef: Ref<HTMLElement | undefined>,
  latencyChartRef: Ref<HTMLElement | undefined>,
  slowRequestChartRef: Ref<HTMLElement | undefined>,
  cacheHitRateChartRef: Ref<HTMLElement | undefined>,
  dbQueryChartRef: Ref<HTMLElement | undefined>,
  circuitBreakerChartRef: Ref<HTMLElement | undefined>
) {
  // 系统资源图表实例
  let cpuChart: EChartsType | null = null
  let memoryChart: EChartsType | null = null

  // 应用监控图表实例列表（顺序：latency, slowReq, cacheHit, dbQuery, cb）
  let appCharts: EChartsType[] = []

  // ResizeObserver 兜底
  let chartResizeObserver: ResizeObserver | null = null

  // ── 系统资源图表 ──────────────────────────────────

  const updateCpuChart = (cpuData: GaugeChartData) => {
    if (!cpuChart || !cpuData || cpuData.usage === undefined) return
    cpuChart.setOption(createGaugeOption(cpuData.usage, 'CPU'))
  }

  const updateMemoryChart = (memoryData: GaugeChartData) => {
    if (!memoryChart || !memoryData || memoryData.percent === undefined) return
    memoryChart.setOption(createGaugeOption(memoryData.percent, '内存'))
  }

  const initSystemCharts = (
    cpuData: GaugeChartData,
    memoryData: GaugeChartData
  ) => {
    if (
      cpuChartRef.value &&
      cpuChartRef.value.clientWidth > 0 &&
      cpuChartRef.value.clientHeight > 0
    ) {
      if (!cpuChart) cpuChart = echarts.init(cpuChartRef.value)
      updateCpuChart(cpuData)
    }
    if (
      memoryChartRef.value &&
      memoryChartRef.value.clientWidth > 0 &&
      memoryChartRef.value.clientHeight > 0
    ) {
      if (!memoryChart) memoryChart = echarts.init(memoryChartRef.value)
      updateMemoryChart(memoryData)
    }
  }

  // ── 应用监控图表渲染函数 ──────────────────────────
  const renderLatencyChart = (chart: EChartsType, data: AppChartData['httpLatency']) => {
    if (!data.length) return
    const endpoints = [...new Set(data.map((d) => d.endpoint))]
    const hours = [...new Set(data.map((d) => new Date(d.timestamp).getHours()))].sort()
    const heatmapData = data.map((d) => [
      hours.indexOf(new Date(d.timestamp).getHours()),
      endpoints.indexOf(d.endpoint),
      Math.round(d.latency)
    ])
    chart.setOption({
      tooltip: { formatter: (params: { value: [number, number, number] }) => `延迟: ${params.value[2]}ms` },
      grid: { top: 40, right: 80, bottom: 40, left: 120, containLabel: false },
      xAxis: { type: 'category', data: hours.map((h) => `${h}:00`), splitArea: { show: true } },
      yAxis: { type: 'category', data: endpoints, splitArea: { show: true } },
      visualMap: {
        min: 0,
        max: 500,
        calculable: true,
        orient: 'vertical',
        right: 10,
        top: 'center',
        inRange: { color: ['#50a3ba', '#eac736', '#d94e5d'] }
      },
      series: [{ type: 'heatmap', data: heatmapData, emphasis: { itemStyle: { shadowBlur: 10 } } }]
    } as EChartsCoreOption)
  }

  const renderSlowRequestChart = (chart: EChartsType, data: AppChartData['slowRequests']) => {
    const top10 = data.slice(0, 10)
    chart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: '3%', right: '4%', bottom: '3%', top: '3%', containLabel: true },
      xAxis: { type: 'value' },
      yAxis: {
        type: 'category',
        data: top10.map((d) => d.endpoint.split('/').pop() || d.endpoint).reverse(),
        axisLabel: { fontSize: 10 }
      },
      series: [
        {
          type: 'bar',
          data: top10
            .map((d) => ({
              value: d.duration,
              itemStyle: {
                color:
                  d.severity === 'critical'
                    ? '#d94e5d'
                    : d.severity === 'error'
                      ? '#eac736'
                      : '#50a3ba'
              }
            }))
            .reverse(),
          label: { show: true, position: 'right', formatter: '{c}ms' }
        }
      ]
    } as EChartsCoreOption)
  }

  const renderCacheHitRateChart = (chart: EChartsType, data: AppChartData['cacheHitRate']) => {
    chart.setOption({
      tooltip: {
        trigger: 'axis',

        formatter: (params: Array<{ value: [number, number] }>) => {
          const time = new Date(params[0].value[0]).toLocaleTimeString()
          return `${time}<br/>Memory: ${(params[0].value[1] * 100).toFixed(1)}%<br/>Redis: ${(params[1].value[1] * 100).toFixed(1)}%`
        }
      },
      legend: { data: ['Memory', 'Redis'], top: 10 },
      grid: { left: '3%', right: '4%', bottom: '3%', top: '15%', containLabel: true },
      xAxis: { type: 'time', axisLabel: { fontSize: 10 } },
      yAxis: {
        type: 'value',
        min: 0,
        max: 1,
        axisLabel: { formatter: (v: number) => `${(v * 100).toFixed(0)}%` }
      },
      series: [
        {
          name: 'Memory',
          type: 'line',
          smooth: true,
          data: data.map((d) => [d.timestamp, d.memory])
        },
        { name: 'Redis', type: 'line', smooth: true, data: data.map((d) => [d.timestamp, d.redis]) }
      ]
    } as EChartsCoreOption)
  }

  const renderDbQueryChart = (chart: EChartsType, data: AppChartData['dbQueryDuration']) => {
    chart.setOption({
      tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
      grid: { left: '3%', right: '4%', bottom: '3%', top: '15%', containLabel: true },
      xAxis: {
        type: 'category',
        data: data.map((d) => d.bucket),
        axisLabel: { rotate: 30, fontSize: 10 }
      },
      yAxis: { type: 'value', name: 'Count' },
      series: [
        {
          type: 'bar',
          data: data.map((d) => ({
            value: d.count,
            itemStyle: {
              color: new graphic.LinearGradient(0, 0, 0, 1, [
                { offset: 0, color: '#83bff6' },
                { offset: 1, color: '#188df0' }
              ])
            }
          })),
          label: { show: true, position: 'top', fontSize: 10 }
        }
      ]
    } as EChartsCoreOption)
  }

  const renderCircuitBreakerChart = (
    chart: EChartsType,
    data: AppChartData['circuitBreaker']
  ) => {
    chart.setOption({
      tooltip: {
        formatter: (params: { dataIndex: number }) => {
          const d = data[params.dataIndex]
          return d
            ? `${d.name}<br/>状态: ${d.state}<br/>失败: ${d.failureCount}<br/>成功: ${d.successCount}`
            : ''
        }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', top: '20%', containLabel: true },
      xAxis: {
        type: 'category',
        data: data.map((d) => d.name),
        axisLabel: { rotate: 30, fontSize: 10 }
      },
      yAxis: { type: 'value', name: '请求数' },
      series: [
        {
          name: '成功',
          type: 'bar',
          stack: 'total',
          data: data.map((d) => d.successCount),
          itemStyle: { color: '#67C23A' }
        },
        {
          name: '失败',
          type: 'bar',
          stack: 'total',
          data: data.map((d) => d.failureCount),
          itemStyle: { color: '#F56C6C' }
        }
      ]
    } as EChartsCoreOption)
  }

  // ── 统一初始化 ────────────────────────────────────
  const initAllCharts = (
    cpuData: GaugeChartData,
    memoryData: GaugeChartData,
    data: AppChartData
  ) => {
    // 初始化系统资源图表
    initSystemCharts(cpuData, memoryData)

    // 初始化应用监控图表
    nextTick(() => {
      appCharts.forEach((c) => c.dispose())
      appCharts = []

      const initChart = (el: HTMLElement | undefined, render: (c: EChartsType) => void) => {
        if (!el || el.clientWidth === 0 || el.clientHeight === 0) return
        const c = echarts.init(el)
        appCharts.push(c)
        render(c)
      }

      initChart(latencyChartRef.value, (c) => renderLatencyChart(c, data.httpLatency))
      initChart(slowRequestChartRef.value, (c) => renderSlowRequestChart(c, data.slowRequests))
      initChart(cacheHitRateChartRef.value, (c) => renderCacheHitRateChart(c, data.cacheHitRate))
      initChart(dbQueryChartRef.value, (c) => renderDbQueryChart(c, data.dbQueryDuration))
      initChart(circuitBreakerChartRef.value, (c) =>
        renderCircuitBreakerChart(c, data.circuitBreaker)
      )
    })
  }

  // ── 统一刷新 ──────────────────────────────────────
  const refreshAllCharts = (
    cpuData: GaugeChartData,
    memoryData: GaugeChartData,
    data: AppChartData
  ) => {
    // 系统资源
    updateCpuChart(cpuData)
    updateMemoryChart(memoryData)

    // 应用监控
    if (appCharts.length === 0) {
      initAllCharts(cpuData, memoryData, data)
      return
    }
    const renders: Array<(c: EChartsType) => void> = [
      (c) => renderLatencyChart(c, data.httpLatency),
      (c) => renderSlowRequestChart(c, data.slowRequests),
      (c) => renderCacheHitRateChart(c, data.cacheHitRate),
      (c) => renderDbQueryChart(c, data.dbQueryDuration),
      (c) => renderCircuitBreakerChart(c, data.circuitBreaker)
    ]
    appCharts.forEach((chart, i) => renders[i]?.(chart))
  }

  // ── 全局 resize 处理 ───────────────────────────────
  const handleResize = () => {
    cpuChart?.resize()
    memoryChart?.resize()
    appCharts.forEach((c) => c.resize())
  }

  // ── ResizeObserver 兜底 ────────────────────────────
  let _debounceTimer: number | null = null

  const setupResizeObserver = (onNeedInit: () => void) => {
    chartResizeObserver = new ResizeObserver(() => {
      // 防抖 300ms，避免高频 resize 导致重复 init
      if (_debounceTimer) clearTimeout(_debounceTimer)
      _debounceTimer = window.setTimeout(() => {
        if (!cpuChart || !memoryChart || appCharts.length === 0) onNeedInit()
      }, 300)
    })
    // 观察所有图表容器
    const refs = [
      cpuChartRef.value,
      memoryChartRef.value,
      latencyChartRef.value,
      slowRequestChartRef.value,
      cacheHitRateChartRef.value,
      dbQueryChartRef.value,
      circuitBreakerChartRef.value
    ]
    for (const el of refs) {
      if (el) chartResizeObserver.observe(el)
    }
  }

  // ── 统一销毁 ──────────────────────────────────────
  const disposeAll = () => {
    if (_debounceTimer) {
      clearTimeout(_debounceTimer)
      _debounceTimer = null
    }
    cpuChart?.dispose()
    cpuChart = null
    memoryChart?.dispose()
    memoryChart = null
    appCharts.forEach((c) => c.dispose())
    appCharts = []
    chartResizeObserver?.disconnect()
    chartResizeObserver = null
  }

  return {
    initSystemCharts,
    updateCpuChart,
    updateMemoryChart,
    initAllCharts,
    refreshAllCharts,
    handleResize,
    setupResizeObserver,
    disposeAll,
    isAllChartsInit: () => (!!cpuChart && !!memoryChart) || appCharts.length > 0
  }
}
