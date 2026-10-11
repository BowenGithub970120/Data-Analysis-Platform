/**
 * useMultiChart - 多图表统一生命周期管理
 *
 * 管理多个 echarts 实例的初始化、更新、resize、销毁。
 * 相比多次调用 useChart（每调用一次注册一个 window resize 监听器），
 * 本 composable 统一管理一个 window resize 监听器，按需触发各实例的 resize。
 *
 * ## 使用方式
 *
 * ```typescript
 * const { chartRefs, initChart, updateChart, resizeAll, disposeAll } = useMultiChart(['chartA', 'chartB'])
 *
 * // 模板中绑定各 ref
 * // <div ref="chartRefs.chartA" />
 *
 * // 业务逻辑中
 * initChart('chartA', { xAxis: {...}, series: [...] })
 * updateChart('chartA', { ... })
 * resizeAll()  // window resize 时调用
 * disposeAll() // onUnmounted 中调用
 * ```
 *
 * @module useMultiChart
 */

import { echarts } from '@/plugins/echarts'
import { onMounted, onBeforeUnmount, onUnmounted } from 'vue'
import type { EChartsCoreOption } from 'echarts'

export interface ChartInstance {
  instance: echarts.ECharts | null
  ref: HTMLElement | undefined
}

const RESIZE_DEBOUNCE_MS = 100

export function useMultiChart(chartNames: string[]) {
  // 每个图表的实例和 DOM ref
  const charts: Record<string, ChartInstance> = {}
  for (const name of chartNames) {
    charts[name] = { instance: null, ref: undefined }
  }

  // 按名称导出 DOM refs（用于模板绑定）
  const chartRefs: Record<string, ReturnType<typeof ref<HTMLElement>>> = {}
  for (const name of chartNames) {
    chartRefs[name] = ref<HTMLElement>()
  }

  let resizeTimer: ReturnType<typeof setTimeout> | null = null
  let mounted = false // eslint-disable-line @typescript-eslint/no-unused-vars -- 生命周期标志（onMounted 回调内赋值/使用）

  // 初始化单个图表
  const initChart = (name: string, options: EChartsCoreOption = {}) => {
    if (!charts[name]) return

    // DOM 切换（v-if）后需要重建实例
    const dom = chartRefs[name]?.value
    const current = charts[name].instance
    if (current && current.getDom() !== dom) {
      try {
        current.dispose()
      } catch (error: unknown) {
        console.error('[useMultiChart->current] error:', error)
        /* noop */
      }
      charts[name].instance = null
    }

    if (!charts[name].instance && dom) {
      charts[name].instance = echarts.init(dom)
    }

    if (charts[name].instance) {
      charts[name].ref = dom
      charts[name].instance.setOption(options)
    }
  }

  // 更新单个图表（不清除旧配置，深度合并）
  const updateChart = (name: string, options: EChartsCoreOption, notMerge = false) => {
    const inst = charts[name]?.instance
    if (!inst) return

    const dom = chartRefs[name]?.value
    if (inst.getDom() !== dom) {
      // DOM 已更换，需要重建
      try {
        inst.dispose()
      } catch (error: unknown) {
        console.error('[useMultiChart->dom] error:', error)
        /* noop */
      }
      charts[name].instance = null
      if (dom) {
        charts[name].instance = echarts.init(dom)
        charts[name].ref = dom
      }
    }

    if (charts[name].instance) {
      charts[name].instance.setOption(options, notMerge)
    }
  }

  // 清空单个图表内容
  const clearChart = (name: string) => {
    charts[name]?.instance?.clear()
  }

  // 获取单个图表实例（暴露给高级场景）
  const getChart = (name: string) => charts[name]?.instance ?? null

  // 触发所有已初始化图表的 resize
  const resizeAll = () => {
    if (resizeTimer) clearTimeout(resizeTimer)
    resizeTimer = setTimeout(() => {
      for (const name of chartNames) {
        charts[name]?.instance?.resize()
      }
    }, RESIZE_DEBOUNCE_MS)
  }

  // 销毁所有图表实例
  const disposeAll = () => {
    if (resizeTimer) {
      clearTimeout(resizeTimer)
      resizeTimer = null
    }
    for (const name of chartNames) {
      if (charts[name].instance) {
        try {
          charts[name].instance.dispose()
        } catch (error: unknown) {
          console.error('[useMultiChart->disposeAll] error:', error)
          /* noop */
        }
        charts[name].instance = null
        charts[name].ref = undefined
      }
    }
  }

  // 按名称销毁单个图表
  const disposeChart = (name: string) => {
    if (charts[name]?.instance) {
      try {
        charts[name].instance.dispose()
      } catch (error: unknown) {
        console.error('[useMultiChart->disposeChart] error:', error)
        /* noop */
      }
      charts[name].instance = null
      charts[name].ref = undefined
    }
  }

  // window resize 时统一触发 resizeAll
  const handleWindowResize = () => resizeAll()

  onMounted(() => {
    mounted = true
    window.addEventListener('resize', handleWindowResize)
  })

  onBeforeUnmount(() => {
    window.removeEventListener('resize', handleWindowResize)
    if (resizeTimer) {
      clearTimeout(resizeTimer)
      resizeTimer = null
    }
  })

  onUnmounted(() => {
    disposeAll()
    mounted = false
  })

  return {
    chartRefs,
    charts,
    initChart,
    updateChart,
    clearChart,
    getChart,
    resizeAll,
    disposeAll,
    disposeChart
  }
}
