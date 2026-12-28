import { ref, nextTick } from 'vue'
import { echarts } from '@/plugins/echarts'
import type { EChartsType } from '@/plugins/echarts'
import { quantMonitorApi } from '@/api/quant/quant-monitor'
import { primaryColor } from '@/utils/ui/runtime-theme'

interface MetricPoint {
  timestamp: string
  value: number
}

export function useMonitorRealtime() {
  const cpuChartRef = ref<HTMLElement | null>(null)
  const memChartRef = ref<HTMLElement | null>(null)
  const diskChartRef = ref<HTMLElement | null>(null)
  const autoRefresh = ref(true)
  const cpuChartInstance = ref<EChartsType | null>(null)
  const memChartInstance = ref<EChartsType | null>(null)
  const diskChartInstance = ref<EChartsType | null>(null)
  const refreshTimer = ref<number | null>(null)

  function buildChartOption(title: string, data: MetricPoint[], color: string) {
    const tss = data.map((d) => d.timestamp.slice(11, 19))
    const vals = data.map((d) => d.value)
    return {
      title: { text: title, left: 'center', textStyle: { fontSize: 13, color: '#64748b' } },
      tooltip: { trigger: 'axis' as const },
      grid: { left: 40, right: 16, top: 36, bottom: 28 },
      xAxis: {
        type: 'category' as const,
        data: tss,
        axisLabel: { fontSize: 10, interval: Math.max(0, tss.length - 2) }
      },
      yAxis: {
        type: 'value' as const,
        max: 100,
        axisLabel: { fontSize: 10, formatter: '{value}%' }
      },
      series: [
        {
          type: 'line' as const,
          data: vals,
          smooth: true,
          lineStyle: { color },
          areaStyle: { color, opacity: 0.08 }
        }
      ]
    }
  }

  /** 安全初始化 ECharts 实例：确保 DOM 元素已渲染且有非零宽高 */
  function safeInitChart(el: HTMLElement): EChartsType | null {
    if (el.clientWidth === 0 || el.clientHeight === 0) {
      return null
    }
    return echarts.init(el)
  }

  async function loadRealtimeMetrics() {
    // 等待 DOM 渲染完成（v-if 切换后 nextTick 确保 DOM 已挂载）
    await nextTick()

    const metrics = ['cpu', 'memory', 'disk'] as const
    const refs = [cpuChartRef.value, memChartRef.value, diskChartRef.value] as const
    const instances = [cpuChartInstance, memChartInstance, diskChartInstance] as const
    const colors = [primaryColor(), '#67c23a', '#e6a23c'] as readonly string[]
    const titles = ['CPU 使用率(%)', '内存使用率(%)', '磁盘使用率(%)'] as const

    for (let i = 0; i < metrics.length; i++) {
      const el = refs[i]
      if (!el) continue
      try {
        const res = await quantMonitorApi.history(metrics[i], 6)
        const data: MetricPoint[] = Array.isArray(res?.data) ? res.data : []
        const option = buildChartOption(titles[i], data, colors[i])
        if (!instances[i].value) {
          const inst = safeInitChart(el as HTMLElement)
          if (!inst) continue // DOM 宽高为 0，跳过本次初始化
          instances[i].value = inst
        }
        instances[i].value!.setOption(option, true)
      } catch (e) {
        console.error('加载' + metrics[i] + '历史失败', e)
      }
    }
  }

  function startAutoRefresh(shouldRefresh: () => boolean) {
    stopAutoRefresh()
    refreshTimer.value = window.setInterval(() => {
      if (shouldRefresh() && autoRefresh.value) loadRealtimeMetrics()
    }, 10000)
  }

  function stopAutoRefresh() {
    if (refreshTimer.value !== null) {
      window.clearInterval(refreshTimer.value)
      refreshTimer.value = null
    }
  }

  function disposeCharts() {
    ;[cpuChartInstance, memChartInstance, diskChartInstance].forEach((ref) => {
      if (ref.value) {
        ref.value.dispose()
        ref.value = null
      }
    })
  }

  return {
    cpuChartRef,
    memChartRef,
    diskChartRef,
    autoRefresh,
    cpuChartInstance,
    memChartInstance,
    diskChartInstance,
    refreshTimer,
    loadRealtimeMetrics,
    startAutoRefresh,
    stopAutoRefresh,
    disposeCharts
  }
}
