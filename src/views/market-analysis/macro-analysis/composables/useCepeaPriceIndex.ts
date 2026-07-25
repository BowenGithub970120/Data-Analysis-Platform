// @ts-nocheck — FIXME: 移除 @ts-nocheck，修复类型错误（审计报告 #9）
import { ref, computed, watch, onMounted } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { ElMessage } from '@/utils/element'
import dayjs from 'dayjs'
import { useMacroAnalysisStore } from '@/store/modules/macro-analysis/main'
import {
  getCepeaPrices,
  uploadCepeaData,
  type CepeaPriceRecord
} from '@/api/market/overseas-live-cattle'
import { useOverseasLiveCattleSync } from './useOverseasLiveCattleSync'

function cssVar(n: string, fb: string): string {
  if (typeof document === 'undefined') return fb
  return getComputedStyle(document.documentElement).getPropertyValue(n).trim() || fb
}

export function useCepeaPriceIndex() {
  const loading = ref(false)
  const uploadLoading = ref(false)
  const error = ref<string | null>(null)
  const records = ref<CepeaPriceRecord[]>([])

  const cpiStore = useMacroAnalysisStore()
  const { uploadTick, notifyUploadComplete } = useOverseasLiveCattleSync()

  async function fetchRecords() {
    loading.value = true
    error.value = null
    try {
      const start = cpiStore.displayDateStart || dayjs().subtract(10, 'year').format('YYYY-MM-DD')
      const end = cpiStore.displayDateEnd || dayjs().format('YYYY-MM-DD')

      const res = await getCepeaPrices({ startDate: start, endDate: end })
      if (res.error) throw new Error(res.error)

      records.value = res.data || []
    } catch (e: unknown) {
      error.value = e.message || '获取 CEPEA 数据失败'
      ElMessage.error(error.value)
    } finally {
      loading.value = false
    }
  }

  async function handleUpload(file: File) {
    uploadLoading.value = true
    try {
      const res = await uploadCepeaData(file)
      if (res.error) throw new Error(res.error)

      ElMessage.success(`上传成功，共导入/更新 ${res.data?.rowCount || 0} 条数据`)
      notifyUploadComplete() // 通知 CME 也刷新
    } catch (e: unknown) {
      ElMessage.error(e.message || '上传失败')
    } finally {
      uploadLoading.value = false
    }
  }

  const chartOption = computed<EChartsCoreOption | null>(() => {
    const data = records.value
    if (!data.length) return null

    const dates = data.map((d) => d.date)
    const pricesBrl = data.map((d) => d.price_brl)
    const pricesUsd = data.map((d) => d.price_usd)

    return {
      title: {
        text: '巴西活牛价格指数 (CEPEA)',
        subtext: '结算现金价，单位：每 arroba (15kg)',
        left: 'center',
        top: 4,
        textStyle: {
          fontSize: 14,
          fontWeight: 600,
          color: cssVar('--el-text-color-primary', '#303133')
        },
        subtextStyle: {
          fontSize: 11,
          color: cssVar('--el-text-color-secondary', '#909399')
        }
      },
      tooltip: {
        trigger: 'axis' as const,
        axisPointer: { type: 'cross' as const },
        formatter: (params: any) => {
          const items = Array.isArray(params) ? params : [params]
          const date = items[0]?.axisValue ?? ''
          const rows = items
            .map((p: any) => {
              const val =
                p.value !== null && p.value !== undefined ? Number(p.value).toFixed(2) : '-'
              return `<span style="display:inline-block;margin-right:5px;border-radius:50%;width:10px;height:10px;background-color:${p.color};"></span>${p.seriesName}: <strong>${val}</strong>`
            })
            .join('<br/>')
          return `<strong>${date}</strong><br/>${rows}`
        }
      },
      legend: {
        data: ['雷亚尔 (BRL/arroba)', '美元 (USD/arroba)'],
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
        boundaryGap: false,
        axisLabel: {
          fontSize: 11,
          formatter: (val: string) => (val?.length > 10 ? val.substring(0, 10) : val)
        }
      },
      yAxis: [
        {
          type: 'value' as const,
          name: '雷亚尔 (BRL/arroba)',
          position: 'left' as const,
          scale: true,
          nameTextStyle: { fontSize: 11 },
          axisLabel: { fontSize: 11, formatter: (val: number) => val.toFixed(2) },
          splitLine: { lineStyle: { type: 'dashed' as const } }
        },
        {
          type: 'value' as const,
          name: '美元 (USD/arroba)',
          position: 'right' as const,
          scale: true,
          nameTextStyle: { fontSize: 11 },
          axisLabel: { fontSize: 11, formatter: (val: number) => val.toFixed(2) },
          splitLine: { show: false }
        }
      ],
      dataZoom: [
        { type: 'slider' as const, start: 0, end: 100, bottom: 32, height: 16 },
        { type: 'inside' as const, start: 0, end: 100 }
      ],
      series: [
        {
          name: '雷亚尔 (BRL/arroba)',
          type: 'line' as const,
          data: pricesBrl,
          yAxisIndex: 0,
          smooth: true,
          symbol: 'circle' as const,
          symbolSize: 3,
          lineStyle: { width: 2, color: '#3b82f6' },
          itemStyle: { color: '#3b82f6' },
          connectNulls: true
        },
        {
          name: '美元 (USD/arroba)',
          type: 'line' as const,
          data: pricesUsd,
          yAxisIndex: 1,
          smooth: true,
          symbol: 'diamond' as const,
          symbolSize: 3,
          lineStyle: { width: 2, color: '#10b981' },
          itemStyle: { color: '#10b981' },
          connectNulls: true
        }
      ]
    } as EChartsCoreOption
  })

  onMounted(() => {
    fetchRecords()
  })

  watch(
    () => [cpiStore.displayDateStart, cpiStore.displayDateEnd] as const,
    ([start, end]) => {
      if (start && end) fetchRecords()
    }
  )

  // 共享同步 — 任一图表上传完成后自动刷新本图表
  watch(uploadTick, () => {
    fetchRecords()
  })

  return {
    loading,
    uploadLoading,
    error,
    records,
    chartOption,
    fetchRecords,
    handleUpload
  }
}
