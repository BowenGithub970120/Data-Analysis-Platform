/**
 * useChinaImports — 海关进口数据 Composable
 *
 * 管理海关月度进口数据（量价双Y轴折线图 + 来源国占比饼图 + 数据表格）。
 */

import { ref, computed, shallowRef } from 'vue'
import type { EChartsCoreOption } from 'echarts'
import { getTableData } from '@/api/market/industry-data'

/** 月度进口数据行 */
export interface MonthlyImportRow {
  date?: string
  year?: number
  month?: number
  import_volume?: number
  import_value?: number
  avg_price?: number
  country?: string
  volume_share?: number
  [key: string]: unknown
}

/** 海关进口图表数据 */
export interface ChinaImportsData {
  monthly: MonthlyImportRow[]
  byCountry: MonthlyImportRow[]
}

/** ECharts 颜色（来自 DESIGN.md Chart Palette） */
const CHART_COLORS = {
  volume: '#378add', // 蓝 — 进口量
  value: '#1d9e75', // 绿 — 进口额
  price: '#f59e0b' // 橙 — 均价
}

export function useChinaImports() {
  // ── 状态 ──
  const loading = ref(false)
  const error = ref<string>()
  const rawData = shallowRef<ChinaImportsData>({ monthly: [], byCountry: [] })

  // ── 图表配置（computed） ──

  /** D1: 月度进口量价双Y轴折线图 */
  const chartOption = computed<EChartsCoreOption>(() => {
    const data = rawData.value.monthly
    if (!data.length) return {}

    const sorted = [...data].sort((a, b) => {
      const aDate = a.date ?? `${a.year ?? ''}-${String(a.month ?? '').padStart(2, '0')}`
      const bDate = b.date ?? `${b.year ?? ''}-${String(b.month ?? '').padStart(2, '0')}`
      return aDate.localeCompare(bDate)
    })

    const xData = sorted.map(
      (r) => r.date ?? `${r.year ?? ''}-${String(r.month ?? '').padStart(2, '0')}`
    )
    const volumeData = sorted.map((r) => r.import_volume ?? null)
    const valueData = sorted.map((r) => r.import_value ?? null)

    return {
      tooltip: {
        trigger: 'axis',
        axisPointer: { type: 'cross', crossStyle: { color: 'var(--text-muted, #999)' } }
      },
      legend: {
        data: ['进口量(吨)', '进口额(万美元)'],
        textStyle: { color: 'var(--text-secondary, #666)' }
      },
      grid: { left: '3%', right: '4%', bottom: '3%', containLabel: true },
      xAxis: {
        type: 'category',
        data: xData,
        axisLabel: {
          color: 'var(--text-muted, #999)',
          rotate: xData.length > 24 ? 45 : 0
        }
      },
      yAxis: [
        {
          type: 'value',
          name: '进口量(吨)',
          nameTextStyle: { color: CHART_COLORS.volume },
          axisLabel: { color: 'var(--text-muted, #999)' }
        },
        {
          type: 'value',
          name: '进口额(万美元)',
          nameTextStyle: { color: CHART_COLORS.value },
          axisLabel: { color: 'var(--text-muted, #999)' }
        }
      ],
      series: [
        {
          name: '进口量(吨)',
          type: 'line',
          data: volumeData,
          itemStyle: { color: CHART_COLORS.volume },
          smooth: true,
          symbol: 'circle',
          symbolSize: 4
        },
        {
          name: '进口额(万美元)',
          type: 'line',
          yAxisIndex: 1,
          data: valueData,
          itemStyle: { color: CHART_COLORS.value },
          smooth: true,
          symbol: 'circle',
          symbolSize: 4
        }
      ]
    }
  })

  /** D2: 来源国占比饼图 */
  const pieOption = computed<EChartsCoreOption>(() => {
    const data = rawData.value.byCountry
    if (!data.length) return {}

    const pieData = data
      .map((r) => ({
        name: r.country ?? '未知',
        value: r.import_volume ?? 0
      }))
      .filter((d) => d.value > 0)

    if (!pieData.length) return {}

    return {
      tooltip: {
        trigger: 'item',
        formatter: '{b}: {c} 吨 ({d}%)'
      },
      legend: {
        orient: 'vertical',
        left: 'left',
        textStyle: { color: 'var(--text-secondary, #666)', fontSize: 12 }
      },
      series: [
        {
          type: 'pie',
          radius: ['40%', '70%'],
          center: ['55%', '50%'],
          data: pieData,
          label: {
            color: 'var(--text-secondary, #666)',
            formatter: '{b}\n{d}%'
          },
          emphasis: {
            itemStyle: {
              shadowBlur: 10,
              shadowOffsetX: 0,
              shadowColor: 'rgba(0, 0, 0, 0.5)'
            }
          }
        }
      ]
    }
  })

  /** D3: 表格数据 */
  const tableData = computed<MonthlyImportRow[]>(() => {
    return [...rawData.value.monthly].sort((a, b) => {
      const aDate = a.date ?? `${a.year ?? ''}-${String(a.month ?? '').padStart(2, '0')}`
      const bDate = b.date ?? `${b.year ?? ''}-${String(b.month ?? '').padStart(2, '0')}`
      return bDate.localeCompare(aDate)
    })
  })

  // ── 数据获取 ──

  async function fetchData(): Promise<void> {
    loading.value = true
    error.value = undefined

    try {
      // 实际表名: monthly_imports（同时包含月度汇总和来源国明细行）
      const res = await getTableData('china_imports', 'monthly_imports', { page_size: 500 })
      const allRows = res.rows as MonthlyImportRow[]

      // 月度汇总: 按 date（yyyy-mm）去重，取无 country 或聚合行
      const monthly = allRows.filter((r) => !r.country)

      // 来源国占比: 在含 origin_country 的行上客户端 GROUP BY
      const countryMap = new Map<string, MonthlyImportRow>()
      for (const row of allRows) {
        const country = row.country ?? row.origin_country
        if (!country) continue
        const key = country as string
        const existing = countryMap.get(key)
        if (existing) {
          existing.import_volume = (existing.import_volume ?? 0) + (row.import_volume ?? 0)
        } else {
          countryMap.set(key, { ...row, country: key })
        }
      }
      const byCountry = Array.from(countryMap.values())

      rawData.value = { monthly, byCountry }
    } catch (err: unknown) {
      error.value = (err instanceof Error ? err.message : '数据加载失败') as string
    } finally {
      loading.value = false
    }
  }

  return {
    data: rawData,
    loading,
    error,
    chartOption,
    pieOption,
    tableData,
    fetchData
  }
}
