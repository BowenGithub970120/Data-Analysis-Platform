/**
 * usePastureHealth — 牧场健康数据 composable
 *
 * 牧区健康数据 composable（GRACE 地下水储量异常）。
 * 提供图表配置和状态管理。
 */
import { ref, computed, watch } from 'vue'
import type { Ref, ComputedRef } from 'vue'
import type { EChartsCoreOption } from 'echarts/core'
import {
  getGraceRegions,
  getGraceSeries,
  getGraceSummary,
  getGraceTrend
} from '@/api/market/cattle-global'
import { useCattleGlobalStore } from '@/store/modules/cattle-global'
import { formatTooltipDate, formatXAxisDate } from '@/utils/cattle-global/date-format'

// 牧区健康数据 composable 返回类型
export interface PastureHealthReturn {
  loading: Ref<boolean>
  error: Ref<string | null>

  selectedRegion: Ref<string>

  // GRACE 地下水储量异常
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

  // GRACE
  const twsData = ref<Record<string, unknown>[]>([])
  const twsSummary = ref<Record<string, unknown>[]>([])
  const twsTrend = ref<Record<string, unknown>>({})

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
      const [graceRegs, graceSum] = await Promise.all([getGraceRegions(), getGraceSummary()])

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
      const [twsRows, trend] = await Promise.all([
        getGraceSeries({
          region,
          start_date: dateStart.value ?? undefined,
          end_date: dateEnd.value ?? undefined
        }),
        getGraceTrend(region)
      ])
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
    selectedRegion,
    twsChartOption,
    twsSummary,
    twsTrend,
    fetchAll,
    selectRegion
  }
}
