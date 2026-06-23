import { ref, computed, watch, type ComputedRef } from 'vue'
import { echarts, type LineSeriesOption } from '@/plugins/echarts'
import {
  calculateDailyCosts,
  calculateStartDate,
  calculateEndDate
} from '../utils/chartCalculations'
import { getDaysBetweenInclusive } from '../utils/helpers'
import {
  calculateInitialZoomEnd,
  type BusinessTableRow,
  type CostItem,
  type EChartSeries,
  parseAmount,
  getThemeColor,
  getThemeColorAlpha,
  normalizeTooltipParams,
  type TooltipSeriesParam
} from './sharedChartTypes'

export function useCostChart(businessData: ComputedRef<BusinessTableRow | undefined>) {
  // ─── 状态 ──────────────────────────────────────────────────────────────
  const chartMode = ref<'total' | 'perTon' | 'percentage'>('total')
  const weightUnit = ref<'ton' | 'kg'>('ton')
  const costChartRef = ref<HTMLElement>()
  let costChartInstance: echarts.ECharts | null = null

  // ─── 计算属性 ──────────────────────────────────────────────────────────
  const costStartDate = computed(() => {
    const formData = businessData.value?._formData
    if (!formData) return ''
    const date = calculateStartDate(formData)
    return date ? date.toLocaleDateString('zh-CN') : ''
  })

  const costEndDate = computed(() => {
    const formData = businessData.value?._formData
    if (!formData) return ''
    const date = calculateEndDate(formData)
    return date.toLocaleDateString('zh-CN')
  })

  const costTotalDays = computed(() => {
    const formData = businessData.value?._formData
    if (!formData) return 0
    const start = calculateStartDate(formData)
    const end = calculateEndDate(formData)
    if (!start) return 0
    return getDaysBetweenInclusive(start, end)
  })

  const totalCost = computed(() => {
    return businessData.value?.totalCost || '0.00'
  })

  const costPerTon = computed(() => {
    const totalStr = businessData.value?.totalCost || '0'
    const total = parseAmount(totalStr)
    const weight = businessData.value?._formData?.purchase?.contractWeight || 0
    if (weight === 0) return '0.00'
    return (total / weight).toFixed(2)
  })

  const costPerKg = computed(() => {
    const totalStr = businessData.value?.totalCost || '0'
    const total = parseAmount(totalStr)
    const weight = businessData.value?._formData?.purchase?.contractWeight || 0
    if (weight === 0) return '0.0000'
    return (total / weight / 1000).toFixed(4)
  })

  const costBreakdown = computed<CostItem[]>(() => {
    const data = businessData.value
    if (!data) return []

    const total = parseAmount(data.totalCost)
    if (total === 0) return []

    const items: CostItem[] = [
      {
        name: '采购成本',
        amount: data.purchaseCost || '0.00',
        percentage: ((parseAmount(data.purchaseCost) / total) * 100).toFixed(2),
        color: '#5470c6',
        type: '按次'
      },
      {
        name: '其他税费成本',
        amount: data.otherTaxCost || '0.00',
        percentage: ((parseAmount(data.otherTaxCost) / total) * 100).toFixed(2),
        color: '#91cc75',
        type: '一次性'
      },
      {
        name: '印花税成本',
        amount: data.stampTaxCost || '0.00',
        percentage: ((parseAmount(data.stampTaxCost) / total) * 100).toFixed(2),
        color: '#fac858',
        type: '一次性'
      },
      {
        name: '仓储成本',
        amount: data.warehouseCost || '0.00',
        percentage: ((parseAmount(data.warehouseCost) / total) * 100).toFixed(2),
        color: '#ee6666',
        type: '时间函数'
      },
      {
        name: '资金成本',
        amount: data.fundCost || '0.00',
        percentage: ((parseAmount(data.fundCost) / total) * 100).toFixed(2),
        color: '#73c0de',
        type: '时间函数'
      },
      {
        name: '银行费用',
        amount: data.bankFeesCost || '0.00',
        percentage: ((parseAmount(data.bankFeesCost) / total) * 100).toFixed(2),
        color: '#3ba272',
        type: '按次'
      }
    ]

    return items.filter((item) => parseAmount(item.amount) > 0)
  })

  const displayBreakdown = computed(() => {
    const data = businessData.value
    if (!data) return []

    const total = parseAmount(data.totalCost)
    const weight = data._formData?.purchase?.contractWeight || 0

    if (total === 0) return []

    const items = costBreakdown.value

    if (chartMode.value === 'perTon') {
      const unitMultiplier = weightUnit.value === 'kg' ? 1000 : 1
      const unitLabel = weightUnit.value === 'kg' ? '公斤' : '吨'

      return items.map((item) => ({
        ...item,
        displayValue:
          weight > 0
            ? `¥${(parseAmount(item.amount) / weight / unitMultiplier).toFixed(4)}/${unitLabel}`
            : '¥0.0000'
      }))
    } else if (chartMode.value === 'percentage') {
      return items.map((item) => ({
        ...item,
        displayValue: `${item.percentage}%`
      }))
    } else {
      return items.map((item) => ({
        ...item,
        displayValue: `¥${item.amount}`
      }))
    }
  })

  // ─── 图表函数 ──────────────────────────────────────────────────────────
  const initCostChart = () => {
    if (!costChartRef.value) return
    costChartInstance = echarts.init(costChartRef.value)
    updateCostChart()
  }

  const updateCostChart = () => {
    if (!costChartInstance) return

    const formData = businessData.value?._formData
    if (!formData) return

    const dailyCostsResult = calculateDailyCosts(formData, businessData.value)
    if (!dailyCostsResult) return

    const { dates, series, todayIndex } = dailyCostsResult

    let seriesData: EChartSeries[]
    let yAxisName: string
    let tooltipFormatter: (params: TooltipSeriesParam[]) => string

    if (chartMode.value === 'perTon') {
      const unitMultiplier = weightUnit.value === 'kg' ? 1000 : 1
      const unitLabel = weightUnit.value === 'kg' ? '公斤' : '吨'

      seriesData = series.map((s) => ({
        ...s,
        data: s.dataPerTon.map((v: number) => v / unitMultiplier)
      }))
      yAxisName = `单位成本（元/${unitLabel}）`
      tooltipFormatter = (rawParams: unknown) => {
        const params = normalizeTooltipParams(rawParams)
        if (params.length === 0) return ''
        let result = `<div style="font-weight: bold; margin-bottom: 8px;">${params[0].axisValue}</div>`
        let total = 0
        params.forEach((item: TooltipSeriesParam) => {
          total += item.value
          result += `
          <div style="display: flex; justify-content: space-between; align-items: center; margin: 4px 0;">
            <span>
              <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: ${item.color}; margin-right: 5px;"></span>
              ${item.seriesName}
            </span>
            <span style="margin-left: 20px; font-weight: bold;">¥${item.value.toFixed(4)}/${unitLabel}</span>
          </div>
        `
        })
        result += `<div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #ddd; font-weight: bold;">总计: ¥${total.toFixed(4)}/${unitLabel}</div>`
        return result
      }
    } else if (chartMode.value === 'percentage') {
      seriesData = series.map((s) => ({
        ...s,
        data: s.percentages
      }))
      yAxisName = '成本占比（%）'
      tooltipFormatter = (rawParams: unknown) => {
        const params = normalizeTooltipParams(rawParams)
        if (params.length === 0) return ''
        let result = `<div style="font-weight: bold; margin-bottom: 8px;">${params[0].axisValue}</div>`
        let total = 0
        params.forEach((item: TooltipSeriesParam) => {
          total += item.value
          result += `
          <div style="display: flex; justify-content: space-between; align-items: center; margin: 4px 0;">
            <span>
              <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: ${item.color}; margin-right: 5px;"></span>
              ${item.seriesName}
            </span>
            <span style="margin-left: 20px; font-weight: bold;">${item.value.toFixed(2)}%</span>
          </div>
        `
        })
        result += `<div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #ddd; font-weight: bold;">总计: ${total.toFixed(2)}%</div>`
        return result
      }
    } else {
      seriesData = series
      yAxisName = '成本金额（元）'
      tooltipFormatter = (rawParams: unknown) => {
        const params = normalizeTooltipParams(rawParams)
        if (params.length === 0) return ''
        let result = `<div style="font-weight: bold; margin-bottom: 8px;">${params[0].axisValue}</div>`
        let total = 0
        params.forEach((item: TooltipSeriesParam) => {
          total += item.value
          result += `
          <div style="display: flex; justify-content: space-between; align-items: center; margin: 4px 0;">
            <span>
              <span style="display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: ${item.color}; margin-right: 5px;"></span>
              ${item.seriesName}
            </span>
            <span style="margin-left: 20px; font-weight: bold;">¥${item.value.toFixed(2)}</span>
          </div>
        `
        })
        result += `<div style="margin-top: 8px; padding-top: 8px; border-top: 1px solid #ddd; font-weight: bold;">总计: ¥${total.toFixed(2)}</div>`
        return result
      }
    }

    const option: echarts.EChartsCoreOption = {
      tooltip: {
        trigger: 'axis',
        axisPointer: {
          type: 'cross',
          label: { backgroundColor: '#6a7985' }
        },
        formatter: (rawParams: unknown) => tooltipFormatter(rawParams as TooltipSeriesParam[])
      },
      legend: {
        data: seriesData
          .map((s) => s.name)
          .filter((name): name is string => typeof name === 'string'),
        top: 10,
        textStyle: { fontSize: 12 }
      },
      grid: {
        left: '3%',
        right: '4%',
        bottom: 50,
        top: 60,
        containLabel: true
      },
      dataZoom: [
        {
          type: 'slider',
          show: true,
          xAxisIndex: [0],
          start: 0,
          end: calculateInitialZoomEnd(dates.length),
          height: 20,
          bottom: 10,
          borderColor: '#ddd',
          fillerColor: getThemeColorAlpha(0.15),
          handleStyle: { color: getThemeColor() },
          textStyle: { color: '#666' }
        },
        {
          type: 'inside',
          xAxisIndex: [0],
          start: 0,
          end: calculateInitialZoomEnd(dates.length)
        }
      ],
      xAxis: {
        type: 'category',
        boundaryGap: false,
        data: dates,
        axisLabel: {
          rotate: 45,
          fontSize: 11,
          interval: 'auto',
          showMinLabel: true,
          showMaxLabel: true
        }
      },
      yAxis: {
        type: 'value',
        name: yAxisName,
        axisLabel: {
          formatter: (value: number) => {
            if (chartMode.value === 'percentage') {
              return value.toFixed(0) + '%'
            }
            if (value >= 10000) {
              return (value / 10000).toFixed(1) + '万'
            }
            return value.toFixed(0)
          }
        }
      },
      series: seriesData.map((s) => ({
        name: typeof s.name === 'string' ? s.name : '',
        type: 'line' as const,
        stack: 'Total',
        areaStyle: {},
        emphasis: { focus: 'series' },
        data: (s as { data?: number[] }).data ?? [],
        itemStyle: {
          color: Array.isArray(s.color) ? s.color[0] : s.color
        },
        showSymbol: false,
        smooth: true,
        markLine:
          s.name === seriesData[0].name && todayIndex >= 0
            ? {
                silent: true,
                symbol: 'none',
                animation: false,
                data: [
                  {
                    xAxis: todayIndex,
                    label: {
                      formatter: '今天',
                      position: 'end',
                      color: 'rgba(34, 197, 94, 0.8)',
                      fontSize: 12,
                      fontWeight: 'bold'
                    },
                    lineStyle: {
                      color: 'rgba(34, 197, 94, 0.5)',
                      width: 2,
                      type: 'dashed'
                    }
                  }
                ]
              }
            : undefined
      }))
    }

    costChartInstance.setOption(option)
  }

  // ─── 监听器 ────────────────────────────────────────────────────────────
  watch(
    () => businessData.value,
    () => {
      if (costChartInstance) {
        updateCostChart()
      }
    },
    { deep: true }
  )

  watch(chartMode, () => {
    updateCostChart()
  })

  watch(weightUnit, () => {
    updateCostChart()
  })

  // ─── 公开 API ──────────────────────────────────────────────────────────
  return {
    // State
    chartMode,
    weightUnit,
    costChartRef,
    // Computeds
    costStartDate,
    costEndDate,
    costTotalDays,
    totalCost,
    costPerTon,
    costPerKg,
    costBreakdown,
    displayBreakdown,
    // Functions
    initCostChart,
    updateCostChart,
    // Chart instance (for lifecycle disposal)
    costChartInstance: () => costChartInstance
  }
}
