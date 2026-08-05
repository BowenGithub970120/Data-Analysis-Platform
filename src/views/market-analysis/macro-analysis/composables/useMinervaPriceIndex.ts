// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
import { ref, computed, watch } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import {
  getMinervaData,
  getMinervaConfig,
  updateMinervaConfig,
  refreshMinervaData,
  importMinervaExcel,
  type MinervaDataPoint,
  type MinervaConfig
} from '@/api/market/minerva-price'

function cssVar(n: string, fb: string): string {
  if (typeof document === 'undefined') return fb
  return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || fb
}

export function useMinervaPriceIndex() {
  const cpiStore = useMacroAnalysisStore()

  // ── 状态 ──
  const loading = ref(false)
  const data = ref<MinervaDataPoint[]>([])
  const config = ref<MinervaConfig>({ source_path: '', data_version: 0, row_count: 0 })
  const configLoading = ref(false)
  const refreshLoading = ref(false)
  const importLoading = ref(false)

  // ── 图表 Option（按 cpiStore 的数据周期裁剪） ──
  const chartOption = computed(() => {
    const dateStart = cpiStore.displayDateStart
    const dateEnd = cpiStore.displayDateEnd
    const filtered = data.value.filter((d) => {
      if (dateStart && d.date < dateStart) return false
      if (dateEnd && d.date > dateEnd) return false
      return true
    })
    if (!filtered.length) return null

    const dates = filtered.map((d) => d.date)
    const indexValues = filtered.map((d) => d.index_value)
    const spotPrices = filtered.map((d) => d.spot_price)

    return {
      title: {
        text: 'Minerva-南美牛肉现货价格指数',
        subtext: '更新频率：周度',
        left: 'center',
        top: 4,
        textStyle: {
          fontSize: 14,
          fontWeight: 600,
          color: cssVar('--el-text-color-primary', '#303133')
        },
        subtextStyle: { fontSize: 11, color: cssVar('--el-text-color-secondary', '#909399') }
      },
      tooltip: {
        trigger: 'axis' as const,
        axisPointer: { type: 'cross' as const },
        formatter: (params: Record<string, unknown>) => {
          const items = Array.isArray(params) ? params : [params]
          const date = items[0]?.axisValue ?? ''
          const hint =
            '<div style="font-size:10px;color:#909399;margin-bottom:4px;">基准价：53.83元/千克（2026年第4周）</div>'
          const rows = items
            .map((p: Record<string, unknown>) => {
              const val = p.value !== null && p.value !== undefined ? p.value.toFixed(2) : '-'
              return `<span style="display:inline-block;margin-right:5px;border-radius:50%;width:10px;height:10px;background-color:${p.color};"></span>${p.seriesName}: <strong>${val}</strong>`
            })
            .join('<br/>')
          return `<strong>${date}</strong><br/>${hint}${rows}`
        }
      },
      legend: {
        data: ['Minerva指数', '现货价格(元/千克)'],
        bottom: 0,
        textStyle: { fontSize: 11 }
      },
      grid: {
        left: '3%',
        right: '4%',
        top: 50,
        bottom: 60,
        containLabel: true
      },
      xAxis: {
        type: 'category' as const,
        data: dates,
        axisLabel: {
          fontSize: 11,
          formatter: (val: string) => (val?.length > 10 ? val.substring(0, 10) : val)
        },
        boundaryGap: false
      },
      yAxis: [
        {
          type: 'value' as const,
          name: '指数',
          scale: true,
          nameTextStyle: { fontSize: 11 },
          axisLabel: { fontSize: 11, formatter: (val: number) => val.toFixed(0) },
          splitLine: { lineStyle: { type: 'dashed' as const } }
        },
        {
          type: 'value' as const,
          name: '元/千克',
          scale: true,
          nameTextStyle: { fontSize: 11 },
          axisLabel: { fontSize: 11, formatter: (val: number) => val.toFixed(0) },
          splitLine: { show: false }
        }
      ],
      dataZoom: [
        { type: 'slider' as const, start: 0, end: 100, bottom: 32, height: 16 },
        { type: 'inside' as const, start: 0, end: 100 }
      ],
      series: [
        {
          name: 'Minerva指数',
          type: 'line' as const,
          data: indexValues,
          smooth: true,
          yAxisIndex: 0,
          lineStyle: { color: '#e74c3c', width: 2 },
          itemStyle: { color: '#e74c3c' },
          symbol: 'circle' as const,
          symbolSize: 3,
          connectNulls: true
        },
        {
          name: '现货价格(元/千克)',
          type: 'line' as const,
          data: spotPrices,
          smooth: true,
          yAxisIndex: 1,
          lineStyle: { color: '#3498db', width: 2, type: 'dashed' as const },
          itemStyle: { color: '#3498db' },
          symbol: 'diamond' as const,
          symbolSize: 3,
          connectNulls: true
        }
      ]
    } as EChartsCoreOption
  })

  // ── 方法 ──
  async function fetchData() {
    loading.value = true
    try {
      const res = await getMinervaData()
      if (!res.error) {
        data.value = res.data
      }
    } finally {
      loading.value = false
    }
  }

  async function fetchConfig() {
    configLoading.value = true
    try {
      const res = await getMinervaConfig()
      if (!res.error && res.data) {
        config.value = res.data
      }
    } finally {
      configLoading.value = false
    }
  }

  async function saveConfig(sourcePath: string) {
    const res = await updateMinervaConfig(sourcePath)
    if (res.error) {
      return { success: false, error: res.error }
    }
    await fetchConfig()
    return { success: true, error: null }
  }

  async function doRefresh() {
    refreshLoading.value = true
    try {
      const res = await refreshMinervaData()
      if (res.error) {
        return { success: false, error: res.error }
      }
      await fetchData()
      await fetchConfig()
      return { success: true, error: null, rowCount: res.data?.row_count ?? 0 }
    } finally {
      refreshLoading.value = false
    }
  }

  async function doImport(file: File) {
    importLoading.value = true
    try {
      const res = await importMinervaExcel(file)
      if (res.error) {
        return { success: false, error: res.error }
      }
      await fetchData()
      await fetchConfig()
      return { success: true, error: null, rowCount: res.data?.row_count ?? 0 }
    } finally {
      importLoading.value = false
    }
  }

  // ── 初始化（由父组件显式调用 init） ──
  let _initialized = false

  function init() {
    if (_initialized) return
    _initialized = true
    Promise.all([fetchData(), fetchConfig()])
  }

  return {
    loading,
    data,
    config,
    configLoading,
    refreshLoading,
    importLoading,
    chartOption,
    init,
    fetchData,
    fetchConfig,
    saveConfig,
    doRefresh,
    doImport
  }
}
