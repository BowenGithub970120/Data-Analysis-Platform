import { ref, onMounted, onUnmounted, type Ref } from 'vue'
import { echarts, type EChartsType, type EChartsCoreOption } from '@/plugins/echarts'

export interface UseEChartsReturn {
  chartRef: Ref<HTMLElement | null>
  chartInstance: Ref<EChartsType | null>
  initChart: (theme?: string) => EChartsType | null
  setOption: (option: EChartsCoreOption, notMerge?: boolean) => void
  resize: () => void
}

export function useECharts(): UseEChartsReturn {
  const chartRef = ref<HTMLElement | null>(null)
  const chartInstance = ref<EChartsType | null>(null) as Ref<EChartsType | null>

  function initChart(theme?: string): EChartsType | null {
    if (!chartRef.value) return null
    if (chartInstance.value) {
      chartInstance.value.dispose()
    }
    const instance = echarts.init(chartRef.value, theme) as EChartsType
    chartInstance.value = instance
    return instance
  }

  function setOption(option: EChartsCoreOption, notMerge = true): void {
    if (!chartInstance.value) return
    chartInstance.value.setOption(option, notMerge)
  }

  function resize(): void {
    if (!chartInstance.value) return
    chartInstance.value.resize()
  }

  onMounted(() => {
    window.addEventListener('resize', resize)
  })

  onUnmounted(() => {
    window.removeEventListener('resize', resize)
    if (chartInstance.value) {
      chartInstance.value.dispose()
      chartInstance.value = null
    }
  })

  return {
    chartRef,
    chartInstance,
    initChart,
    setOption,
    resize
  }
}
