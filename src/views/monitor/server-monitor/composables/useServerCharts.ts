// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
/**
 * useServerCharts — ECharts 实例生命周期管理
 *
 * 职责：
 * - 统一管理系统资源 Tab 的 CPU/内存仪表盘（2 个实例）
 * - 统一管理应用监控 Tab 的 6 个仪表盘图表
 * - 封装 init/update/resize/dispose 全生命周期
 * - 提供 ResizeObserver 兜底（DOM 延迟获得尺寸时触发初始化）
 */
import { ref, type Ref } from 'vue'
import { nextTick } from 'vue'
import { echarts, graphic, type EChartsCoreOption } from '@/plugins/echarts'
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

export function useServerCharts(
  cpuChartRef: Ref<HTMLElement | undefined>,
  memoryChartRef: Ref<HTMLElement | undefined>,
  latencyChartRef: Ref<HTMLElement | undefined>,
  slowRequestChartRef: Ref<HTMLElement | undefined>,
  cacheHitRateChartRef: Ref<HTMLElement | undefined>,
  dbQueryChartRef: Ref<HTMLElement | undefined>,
  circuitBreakerChartRef: Ref<HTMLElement | undefined>,
  systemResourceChartRef: Ref<HTMLElement | undefined>
) {
  // 系统资源图表实例
  let cpuChart: echarts.ECharts | null = null
  let memoryChart: echarts.ECharts | null = null

  // 应用监控图表实例列表（顺序：latency, slowReq, cacheHit, dbQuery, cb, sysRes）
  let appCharts: echarts.ECharts[] = []

  // ResizeObserver 兜底
  let chartResizeObserver: ResizeObserver | null = null

  // ── 系统资源图表 ──────────────────────────────────
  const updateCpuChart = (cpuData: Record<string, unknown>) => {
    if (!cpuChart || !cpuData) return
    cpuChart.setOption({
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
          data: [{ value: cpuData.usage, name: 'CPU' }]
        }
      ]
    })
  }

  const updateMemoryChart = (memoryData: Record<string, unknown>) => {
    if (!memoryChart || !memoryData) return
    memoryChart.setOption({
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
          data: [{ value: memoryData.percent, name: '内存' }]
        }
      ]
    })
  }

  const initSystemCharts = (
    cpuData: Record<string, unknown>,
    memoryData: Record<string, unknown>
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
  const renderLatencyChart = (chart: echarts.ECharts, data: AppChartData['httpLatency']) => {
    if (!data.length) return
    const endpoints = [...new Set(data.map((d) => d.endpoint))]
    const hours = [...new Set(data.map((d) => new Date(d.timestamp).getHours()))].sort()
    const heatmapData = data.map((d) => [
      hours.indexOf(new Date(d.timestamp).getHours()),
      endpoints.indexOf(d.endpoint),
      Math.round(d.latency)
    ])
    chart.setOption({
      tooltip: { formatter: (params: Record<string, unknown>) => `延迟: ${params.value[2]}ms` },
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

  const renderSlowRequestChart = (chart: echarts.ECharts, data: AppChartData['slowRequests']) => {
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

  const renderCacheHitRateChart = (chart: echarts.ECharts, data: AppChartData['cacheHitRate']) => {
    chart.setOption({
      tooltip: {
        trigger: 'axis',

        formatter: (params: Record<string, unknown>) => {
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

  const renderDbQueryChart = (chart: echarts.ECharts, data: AppChartData['dbQueryDuration']) => {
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
    chart: echarts.ECharts,
    data: AppChartData['circuitBreaker']
  ) => {
    chart.setOption({
      tooltip: {
        formatter: (params: Record<string, unknown>) => {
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

  const renderSystemResourceChart = (
    chart: echarts.ECharts,
    data: AppChartData['systemResource']
  ) => {
    chart.setOption({
      tooltip: { formatter: '{a} <br/>{b} : {c}%' },
      series: [
        {
          name: 'CPU',
          type: 'gauge',
          center: ['50%', '30%'],
          radius: '40%',
          progress: { show: true },
          itemStyle: { color: '#409EFF' },
          detail: { formatter: '{value}%', fontSize: 12 },
          data: [{ value: Number(data.cpu.toFixed(1)), name: 'CPU' }]
        },
        {
          name: '内存',
          type: 'gauge',
          center: ['50%', '70%'],
          radius: '40%',
          progress: { show: true },
          itemStyle: { color: '#67C23A' },
          detail: { formatter: '{value}%', fontSize: 12 },
          data: [{ value: Number(data.memory.toFixed(1)), name: 'Memory' }]
        },
        {
          name: '磁盘',
          type: 'gauge',
          center: ['85%', '50%'],
          radius: '35%',
          progress: { show: true },
          itemStyle: { color: '#E6A23C' },
          detail: { formatter: '{value}%', fontSize: 10 },
          data: [{ value: Number(data.disk.toFixed(1)), name: 'Disk' }]
        }
      ]
    } as EChartsCoreOption)
  }

  const initAppCharts = (data: AppChartData) => {
    nextTick(() => {
      appCharts.forEach((c) => c.dispose())
      appCharts = []

      const initChart = (el: HTMLElement | undefined, render: (c: echarts.ECharts) => void) => {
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
      initChart(systemResourceChartRef.value, (c) =>
        renderSystemResourceChart(c, data.systemResource)
      )
    })
  }

  const refreshAppCharts = (data: AppChartData) => {
    if (appCharts.length === 0) {
      initAppCharts(data)
      return
    }
    const renders = [
      (c: echarts.ECharts) => renderLatencyChart(c, data.httpLatency),
      (c: echarts.ECharts) => renderSlowRequestChart(c, data.slowRequests),
      (c: echarts.ECharts) => renderCacheHitRateChart(c, data.cacheHitRate),
      (c: echarts.ECharts) => renderDbQueryChart(c, data.dbQueryDuration),
      (c: echarts.ECharts) => renderCircuitBreakerChart(c, data.circuitBreaker),
      (c: echarts.ECharts) => renderSystemResourceChart(c, data.systemResource)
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
  const setupResizeObserver = (onNeedInit: () => void) => {
    chartResizeObserver = new ResizeObserver(() => {
      if (!cpuChart || !memoryChart) onNeedInit()
    })
    if (cpuChartRef.value) chartResizeObserver.observe(cpuChartRef.value)
    if (memoryChartRef.value) chartResizeObserver.observe(memoryChartRef.value)
  }

  // ── 统一销毁 ──────────────────────────────────────
  const disposeAll = () => {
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
    initAppCharts,
    refreshAppCharts,
    handleResize,
    setupResizeObserver,
    disposeAll,
    // 暴露给外部用于判断是否已初始化
    isSystemChartsInit: () => !!cpuChart && !!memoryChart,
    isAppChartsInit: () => appCharts.length > 0
  }
}
