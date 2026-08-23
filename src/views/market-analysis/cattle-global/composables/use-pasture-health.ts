/**
 * usePastureHealth — 牧场健康数据 composable
 *
 * 合并 NDVI 植被指数 + GRACE 地下水储量两个数据源，
 * 提供图表配置和状态管理。
 */
import { ref, computed, watch } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import {
  getNdviRegions,
  getNdviSeries,
  getNdviSummary,
  getGraceRegions,
  getGraceSeries,
  getGraceSummary,
  getGraceTrend
} from '@/api/market/cattle-global'
import { useCattleGlobalStore } from '@/store/modules/cattle-global'
import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

// 牧区中文标签
const REGION_LABELS: Record<string, string> = {
  brazil_cerrado: '巴西塞拉多',
  argentina_pampas: '阿根廷潘帕斯',
  australia_qld: '澳大利亚昆士兰',
  australia_nsw: '澳大利亚新南威尔士',
  us_central: '美国中部平原',
  uruguay: '乌拉圭',
  paraguay: '巴拉圭',
  europe_france: '欧洲法国'
}

// 牧区颜色
const REGION_COLORS: Record<string, string> = {
  brazil_cerrado: '#27ae60',
  argentina_pampas: '#3498db',
  australia_qld: '#e67e22',
  australia_nsw: '#f39c12',
  us_central: '#e74c3c',
  uruguay: '#9b59b6',
  paraguay: '#1abc9c',
  europe_france: '#34495e'
}

export interface PastureHealthReturn {
  loading: Ref<boolean>
  error: Ref<string | null>

  // NDVI / GEE 多维环境
  ndviChartOption: ComputedRef<EChartsCoreOption | null>
  ndviSummary: Ref<Record<string, unknown>[]>
  selectedRegion: Ref<string>
  selectedGeeMetric: Ref<string>
  geeMetricMeta: Record<string, { label: string; unit: string; min?: number; max?: number }>

  // GRACE
  twsChartOption: ComputedRef<EChartsCoreOption | null>
  twsSummary: Ref<Record<string, unknown>[]>
  twsTrend: Ref<Record<string, unknown>>

  // 操作
  fetchAll: () => Promise<void>
  selectRegion: (region: string) => void
}

export function usePastureHealth(): PastureHealthReturn {
  const store = useCattleGlobalStore()
  const dateStart = computed(() => store.displayDateStart)
  const dateEnd = computed(() => store.displayDateEnd)

  const loading = ref(false)
  const error = ref<string | null>(null)
  const selectedRegion = ref('brazil_cerrado')

  // NDVI
  const ndviData = ref<Record<string, unknown>[]>([])
  const ndviSummary = ref<Record<string, unknown>[]>([])

  // GRACE
  const twsData = ref<Record<string, unknown>[]>([])
  const twsSummary = ref<Record<string, unknown>[]>([])
  const twsTrend = ref<Record<string, unknown>>({})

  // 当前选择的 GEE 环境指标
  const selectedGeeMetric = ref<
    'ndvi' | 'evi' | 'soil_moisture' | 'evapotranspiration' | 'temperature' | 'precipitation'
  >('ndvi')

  const GEE_METRIC_META: Record<
    string,
    { label: string; unit: string; min?: number; max?: number }
  > = {
    ndvi: { label: 'NDVI', unit: '0-1', min: 0, max: 1 },
    evi: { label: 'EVI', unit: '0-1', min: 0, max: 1 },
    soil_moisture: { label: '土壤湿度', unit: 'mm' },
    evapotranspiration: { label: '蒸散发', unit: 'mm/day' },
    temperature: { label: '温度', unit: '°C' },
    precipitation: { label: '降水', unit: 'mm/day' }
  }

  // NDVI 图表（支持多指标切换）
  const ndviChartOption = computed<EChartsCoreOption | null>(() => {
    if (!ndviData.value.length) return null

    const metric = selectedGeeMetric.value
    const meta = GEE_METRIC_META[metric]

    const regions = [
      ...new Set(ndviData.value.map((d: Record<string, unknown>) => d.region as string))
    ]
    const dates = [
      ...new Set(ndviData.value.map((d: Record<string, unknown>) => d.date as string))
    ].sort()
    const isMultiYear = dates.length > 24

    const series = regions.map((region: string) => ({
      name: REGION_LABELS[region] || region,
      type: 'line' as const,
      data: dates.map((date: string) => {
        const row = ndviData.value.find(
          (d: Record<string, unknown>) => d.region === region && d.date === date
        )
        return row ? ((row[metric] as number) ?? null) : null
      }),
      smooth: true,
      symbol: 'none',
      lineStyle: { width: 2, color: REGION_COLORS[region] || '#999' }
    }))

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          let html = `<strong>${formatTooltipDate(params[0].axisValue, dates)}</strong><br/>`
          for (const item of params) {
            const val = item.value != null ? item.value : '--'
            html += `${item.marker} ${item.seriesName}: ${val}<br/>`
          }
          return html
        }
      },
      legend: { bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
      grid: isMultiYear
        ? { left: '3%', right: '4%', bottom: 80, top: 40, containLabel: true }
        : { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      ...(isMultiYear
        ? { dataZoom: [{ type: 'slider', bottom: 30, height: 16 }, { type: 'inside' }] }
        : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: 45,
          fontSize: 10,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: {
        type: 'value',
        name: `${meta.label} (${meta.unit})`,
        ...(meta.min != null ? { min: meta.min } : {}),
        ...(meta.max != null ? { max: meta.max } : {})
      },
      series
    } as EChartsCoreOption
  })

  // TWS 图表
  const twsChartOption = computed<EChartsCoreOption | null>(() => {
    if (!twsData.value.length) return null

    const dates = [
      ...new Set(twsData.value.map((d: Record<string, unknown>) => d.date as string))
    ].sort()
    const isMultiYear = dates.length > 24

    return {
      tooltip: {
        trigger: 'axis',
        // eslint-disable-next-line @typescript-eslint/no-explicit-any -- echarts formatter/option 宽松类型（图表配置边界）
        formatter: (params: any) => {
          if (!Array.isArray(params) || params.length === 0) return ''
          const item = params[0]
          const rawDate = item.axisValue
          let html = `<strong>${formatTooltipDate(rawDate, dates)}</strong><br/>`
          html += `陆地水储量异常: ${item.value != null ? item.value.toFixed(2) + ' 厘米' : '-'}<br/>`
          // 不确定性
          const rawRow = twsData.value[item.dataIndex]
          if (rawRow) {
            const uncertainty = rawRow.uncertainty_cm as number | undefined
            if (uncertainty != null) {
              html += `<span style="font-size:11px;color:var(--text-secondary)">不确定性: ±${uncertainty.toFixed(2)} 厘米</span><br/>`
            }
            const source = rawRow.source as string | undefined
            if (source) {
              html += `<span style="font-size:11px;color:var(--text-secondary)">数据源: ${source}</span>`
            }
          }
          return html
        }
      },
      legend: { bottom: 0, type: 'scroll', textStyle: { fontSize: 11 } },
      grid: isMultiYear
        ? { left: '3%', right: '4%', bottom: 80, top: 40, containLabel: true }
        : { left: '3%', right: '4%', bottom: '3%', top: 40, containLabel: true },
      ...(isMultiYear
        ? { dataZoom: [{ type: 'slider', bottom: 30, height: 16 }, { type: 'inside' }] }
        : {}),
      xAxis: {
        type: 'category',
        data: dates,
        axisLabel: {
          rotate: 45,
          fontSize: 10,
          formatter: (value: string) => formatXAxisDate(value, dates)
        }
      },
      yAxis: { type: 'value', name: '陆地水储量异常 (厘米)' },
      series: [
        {
          name: '陆地水储量异常',
          type: 'bar',
          data: dates.map((date: string) => {
            const row = twsData.value.find((d: Record<string, unknown>) => d.date === date)
            return row ? ((row.tws_anomaly_cm as number) ?? null) : null
          }),
          itemStyle: {
            color: (params: { value: number }) => {
              return (params.value ?? 0) >= 0 ? '#3498db' : '#e74c3c'
            }
          }
        }
      ]
    } as EChartsCoreOption
  })

  async function fetchAll(): Promise<void> {
    loading.value = true
    error.value = null
    try {
      const [ndviRegs, ndviSum, graceRegs, graceSum] = await Promise.all([
        getNdviRegions(),
        getNdviSummary(),
        getGraceRegions(),
        getGraceSummary()
      ])
      ndviSummary.value = ndviSum

      if (ndviRegs.length > 0) {
        const ndviRows = await getNdviSeries({
          region: selectedRegion.value,
          start_date: dateStart.value ?? undefined,
          end_date: dateEnd.value ?? undefined
        })
        ndviData.value = ndviRows
      }

      twsSummary.value = graceSum

      if (graceRegs.length > 0) {
        const twsRows = await getGraceSeries({
          region: selectedRegion.value,
          start_date: dateStart.value ?? undefined,
          end_date: dateEnd.value ?? undefined
        })
        twsData.value = twsRows
      }

      const trend = await getGraceTrend(selectedRegion.value)
      twsTrend.value = trend
    } catch (e) {
      error.value = e instanceof Error ? e.message : '数据获取失败'
    } finally {
      loading.value = false
    }
  }

  async function selectRegion(region: string): Promise<void> {
    selectedRegion.value = region
    loading.value = true
    try {
      const [ndviRows, twsRows, trend] = await Promise.all([
        getNdviSeries({
          region,
          start_date: dateStart.value ?? undefined,
          end_date: dateEnd.value ?? undefined
        }),
        getGraceSeries({
          region,
          start_date: dateStart.value ?? undefined,
          end_date: dateEnd.value ?? undefined
        }),
        getGraceTrend(region)
      ])
      ndviData.value = ndviRows
      twsData.value = twsRows
      twsTrend.value = trend
    } catch (e) {
      error.value = e instanceof Error ? e.message : '数据获取失败'
    } finally {
      loading.value = false
    }
  }

  // 监听全局日期范围变化，自动刷新当前牧区数据
  watch([dateStart, dateEnd], () => {
    if (selectedRegion.value) {
      fetchAll()
    }
  })

  return {
    loading,
    error,
    ndviChartOption,
    ndviSummary,
    selectedRegion,
    selectedGeeMetric,
    geeMetricMeta: GEE_METRIC_META,
    twsChartOption,
    twsSummary,
    twsTrend,
    fetchAll,
    selectRegion
  }
}
